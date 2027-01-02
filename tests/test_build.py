"""Tests of the build cache: python tests/test_build.py"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build
import compiler

ROOT = Path(__file__).resolve().parent.parent


class Cache(unittest.TestCase):
    def test_object_finished_by_another_process_first_is_not_replaced(self):
        """The other process may be linking it: on Windows replacing it makes that link fail."""
        with tempfile.TemporaryDirectory() as d:
            old = os.environ.get("VIPER_CACHE")
            os.environ["VIPER_CACHE"] = d
            try:
                def command(out):
                    final = out.with_name(out.name.split(".")[0] + ".o")
                    final.write_text("theirs")
                    return [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').write('ours')", str(out)]
                obj = build.cached(build.find_compiler(), "x", b"content", command)
                self.assertEqual(obj.read_text(), "theirs")
                self.assertEqual([p.name for p in obj.parent.glob("x-*")], [obj.name])
            finally:
                if old is None:
                    del os.environ["VIPER_CACHE"]
                else:
                    os.environ["VIPER_CACHE"] = old


class CacheContent(unittest.TestCase):
    def test_a_new_version_of_a_library_is_noticed(self):
        """Its header decides what the object file contains."""
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d, CPLUS_INCLUDE_PATH=d):
            source, header = Path(d) / "ext_x.cpp", Path(d) / "zlib.h"
            source.write_text("#include <zlib.h>\nint x = ZLIB_VERNUM;\n")
            made = set()
            for version in ("1", "2", "1"):
                header.write_text(f"#define ZLIB_VERNUM {version}\n")
                build.library_headers.cache_clear()
                made.add(build.cached_object(build.find_compiler(), source, []).name)
            self.assertEqual(len(made), 2)

    def test_damaged_objects_are_made_again(self):
        """A power cut can leave a file with its length and no content, or only a part of it."""
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d, VIPER_TRAINED="0"):
            src, exe = Path(d) / "p.py", Path(d) / "p.exe"
            src.write_text("print('fine')\n")
            make = lambda: subprocess.run([sys.executable, ROOT / "viper.py", src, "-o", exe], capture_output=True, text=True)
            self.assertEqual(make().returncode, 0)
            for damage in (lambda b: bytes(len(b)), lambda b: b[:len(b) // 2], lambda b: b""):
                for f in build.cache_dir().glob("*.o"):
                    f.write_bytes(damage(f.read_bytes()))
                exe.unlink()
                r = make()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(subprocess.run([exe], capture_output=True, text=True).stdout, "fine\n")


class CacheSize(unittest.TestCase):
    def test_oldest_files_go_first_and_recent_ones_stay(self):
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d, VIPER_CACHE_MB="2"):
            now = time.time()
            for name, age in (("new", 0), ("recent", 1800), ("used", 7200), ("old", 90000)):
                f = build.cache_dir() / f"{name}.o"
                f.write_bytes(bytes(900_000))
                os.utime(f, (now - age, now - age))
            build.clean_cache()
            self.assertEqual(sorted(f.stem for f in build.cache_dir().glob("*.o")), ["new", "recent"])
            os.environ["VIPER_CACHE_MB"] = "0"
            build.clean_cache()
            self.assertEqual(sorted(f.stem for f in build.cache_dir().glob("*.o")), ["new", "recent"])


class CacheFolders(unittest.TestCase):
    def test_precompiled_headers_count_and_go_too(self):
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d, VIPER_CACHE_MB="2"):
            now = time.time()
            for name, age in (("header-new", 60), ("header-used", 7200), ("header-old", 90000), ("tables-old", 90000), ("tmpabandoned", 200000), ("tmpbusy", 60), ("packages", 900000)):
                f = build.cache_dir() / name
                f.mkdir()
                (f / "data").write_bytes(bytes(900_000))
                os.utime(f, (now - age, now - age))
            build.clean_cache()
            self.assertEqual(sorted(f.name for f in build.cache_dir().iterdir()), ["header-new", "header-used", "packages", "tmpbusy"])

    def test_a_header_in_use_becomes_recent(self):
        d = build.header_dir(build.find_compiler(), build.FLAGS)
        os.utime(d, (1e9, 1e9))
        build.header_dir(build.find_compiler(), build.FLAGS)
        self.assertGreater(d.stat().st_mtime, time.time() - 60)


class Private(unittest.TestCase):
    """What an executable tells about the machine it was made on and about its source."""
    def make(self, code, *names):
        with tempfile.TemporaryDirectory() as d:
            src, exe = Path(d) / "app.py", Path(d) / "app.exe"
            src.write_text(code, encoding="utf-8")
            units, _ = compiler.translate(src)
            build.build(units, exe)
            text = "\n".join(u.code for u in units)
            return exe.read_bytes(), text, subprocess.run([exe], capture_output=True, text=True).stdout

    def test_no_path_of_this_machine(self):
        data, _, out = self.make("import ssl, sqlite3, zlib, ctypes\nprint(1)\n")
        self.assertEqual(out, "1\n")
        for folder in {str(ROOT), str(Path.home()), tempfile.gettempdir()}:
            for text in (folder, folder.replace("\\", "/")):
                self.assertNotIn(text.lower().encode(), data.lower())

    DOCS = '''"""note of the module"""
import enum, json, ssl
def f():
    """note of the function"""
class C:
    """note of the class"""
    def m(self):
        """note of the method"""
'''

    def test_docstrings_nobody_reads_stay_out(self):
        _, code, out = self.make(self.DOCS + "print(f(), C().m())\n")
        self.assertEqual(out, "None None\n")
        self.assertNotIn("note of the", code)

    def test_docstrings_that_are_read_are_there(self):
        for use, want in (("print(__doc__)", "note of the module"), ("print(f.__doc__, C.__doc__)", "note of the function note of the class"), ("print(getattr(C.m, '__doc__'))", "note of the method"),
                          ("import inspect; print(inspect.getdoc(C))", "note of the class"), ("print(globals()['__doc__'])", "note of the module"),
                          ("import unittest\nclass T(unittest.TestCase):\n    def runTest(self):\n        'note of the test'\nprint(T().shortDescription())", "note of the test"),
                          ("import cmd\nclass S(cmd.Cmd):\n    def do_x(self, a):\n        'note of the command'\nS().onecmd('help x')", "note of the command")):
            self.assertEqual(self.make(self.DOCS + use + "\n")[2], want + "\n", use)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_only_system_libraries_that_cannot_be_replaced(self):
        """Windows looks in the folder of the program first, except for the libraries it knows."""
        import re
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\KnownDLLs") as k:
            known = {str(winreg.EnumValue(k, i)[1]).lower() for i in range(winreg.QueryInfoKey(k)[1])}
        data, _, _ = self.make("import ssl, winsound, sqlite3, ctypes, socket, subprocess, mmap, uuid\nprint(1)\n")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.exe"
            f.write_bytes(data)
            r = subprocess.run([Path(build.find_compiler()).with_name("objdump.exe"), "-p", f], capture_output=True, text=True).stdout
        used = {x.lower() for x in re.findall(r"DLL Name: (\S+)", r)}
        self.assertTrue(used)
        self.assertEqual(used - known, set())


class Accents(unittest.TestCase):
    def test_folders_and_names_with_any_letters(self):
        for name in ("Caffè", "日本語 Ω"):
            with tempfile.TemporaryDirectory() as d:
                top = Path(d) / name
                (top / "tmp").mkdir(parents=True)
                (top / f"mod_è.py").write_text("x = 'ok'\n", encoding="utf-8")
                (top / f"{name}.py").write_text("import mod_è\nprint(mod_è.x)\n", encoding="utf-8")
                env = dict(os.environ, TEMP=str(top / "tmp"), TMP=str(top / "tmp"), TMPDIR=str(top / "tmp"), PYTHONUTF8="1", VIPER_CACHE=str(top / "cache"), VIPER_TRAINED=str(int(name == "Caffè")))
                r = subprocess.run([sys.executable, ROOT / "viper.py", top / f"{name}.py", "--run"], capture_output=True, text=True, encoding="utf-8", env=env)
                self.assertEqual((r.returncode, r.stdout), (0, "ok\n"), r.stderr)
                self.assertNotIn("did not work", r.stderr)
                r = subprocess.run([sys.executable, ROOT / "viper.py", top / f"{name}.py", "-o", top / f"{name}.exe"], capture_output=True, text=True, encoding="utf-8", env=env)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(subprocess.run([top / f"{name}.exe"], capture_output=True, text=True).stdout, "ok\n")


class Output(unittest.TestCase):
    def test_a_source_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            src, other, noext = Path(d) / "app.py", Path(d) / "other.py", Path(d) / "tool.cpp"
            for f in (src, other, noext):
                f.write_text("print(1)\n")
            for file, out in ((src, "app.py"), (src, "other.py"), (src, "new.py"), (src, "../" + Path(d).name + "/APP.PY"), (src, "."), (noext, "tool.cpp")):
                r = subprocess.run([sys.executable, ROOT / "viper.py", file, "-o", Path(d) / out], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0, out)
                self.assertIn("-o", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
            self.assertEqual({f.read_text() for f in (src, other, noext)}, {"print(1)\n"})
            self.assertFalse((Path(d) / "new.py").exists())


class Embedded(unittest.TestCase):
    def test_private_files_stay_out_and_the_others_are_listed(self):
        with tempfile.TemporaryDirectory() as d:
            top = Path(d) / "site"
            secret = ("templates/.env", "templates/.git/config", "static/server.key", "static/id_rsa", "static/data.sqlite3", "templates/page.html~", "templates/page.html.bak",
                      "static/view.py", "static/.page.swp", "fixtures/dump.sql", "templates/__pycache__/x.txt")
            for name in ("templates/page.html", "static/css/site.css", *secret):
                f = top / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("SECRET" if name in secret else "public")
            (Path(d) / "outside.txt").write_text("SECRET")
            try:
                (top / "static" / "link.txt").symlink_to(Path(d) / "outside.txt")
            except OSError:
                pass                                         # Windows wants a privilege for links
            (top / "app.py").write_text("import flask\n")
            c = compiler.Compiler(top / "app.py")
            mod = compiler.Module("app", top / "app.py", "import flask\n", False)
            c.site_files(mod)
            self.assertEqual(sorted(c.resources), ["static/css/site.css", "templates/page.html"])
            text = " ".join(c.warnings)
            for name in ("page.html", "site.css", "server.key", "data.sqlite3"):
                self.assertIn(name, text)


class Licenses(unittest.TestCase):
    def test_notices_of_what_the_program_contains(self):
        with tempfile.TemporaryDirectory() as d:
            top = Path(d)
            info = top / "site" / "vipertest_lic-1.0.dist-info"
            (info / "licenses").mkdir(parents=True)
            (top / "site" / "vipertest_lic.py").write_text("x = 1\n")
            (info / "METADATA").write_text("Metadata-Version: 2.1\nName: vipertest_lic\nVersion: 1.0\nLicense-Expression: MIT\n")
            (info / "RECORD").write_text("vipertest_lic.py,,\n")
            (info / "licenses" / "LICENSE.txt").write_text("terms of vipertest_lic è", encoding="utf-8")
            (top / "app.py").write_text("import vipertest_lic, zlib, numpy\nprint(1)\n")
            r = subprocess.run([sys.executable, ROOT / "viper.py", top / "app.py", "-I", top / "site", "-o", top / "app.exe", "--licenses", top / "notices.txt"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = (top / "notices.txt").read_text(encoding="utf-8")
            for part in ("Viper Runtime Library Exception", "PYTHON SOFTWARE FOUNDATION LICENSE", "vipertest_lic 1.0", "terms of vipertest_lic è", "zlib", "Jean-loup Gailly", "GCC", "NumPy Developers"):
                self.assertIn(part, text)
            self.assertNotIn("\nOpenSSL\n===", text)
            self.assertNotIn(str(top), text)
            r = subprocess.run([sys.executable, ROOT / "viper.py", top / "app.py", "-I", top / "site", "--licenses", top / "app.py"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("import", (top / "app.py").read_text())


class Units(unittest.TestCase):
    def test_program_called_main_has_its_own_source_file(self):
        """The unit of main.py and the one with the C++ main() have the same name and are compiled at the same time."""
        used, real = [], build.run
        build.run = lambda command: used.append(Path(command[command.index("-c") + 1]).name)
        try:
            with tempfile.TemporaryDirectory() as d:
                units, _ = compiler.translate(ROOT / "tests" / "cases" / "main.py")
                for u in units:
                    if not u.library:
                        build.unit_object(build.find_compiler(), u, d)
        finally:
            build.run = real
        self.assertGreaterEqual(len(used), 2)
        self.assertEqual(len({n.lower() for n in used}), len(used))


class ImportsByName(unittest.TestCase):
    """What installed packages load by names made while they run."""
    FILES = {
        "kit/__init__.py": "from importlib import import_module\ndef load(names): return [import_module(n).NAME for n in names]\n",
        "kit/first.py": "NAME = 'first'\n",
        "plug/__init__.py": "import kit\nNAMES = ['kit.first', 'plug.second']\ndef run(): return kit.load(NAMES)\n",
        "plug/second.py": "NAME = 'second'\n",
        "tables/__init__.py": "def get(n): return __import__('tables.x%03x' % n, fromlist=['data']).data\n",
        "tables/x000.py": "data = 'zero'\n", "tables/x01f.py": "data = 'thirty-one'\n",
        "lazy/__init__.py": "from importlib import import_module\nfrom lazy.case import snake\ndef __getattr__(n):\n    path = f'._{snake(n)}'\n    return getattr(import_module(path, package='lazy'), n)\n",
        "lazy/case.py": "import re\ndef snake(n): return re.sub('(?<!^)([A-Z])', r'_\\1', n).lower()\n",
        "lazy/_tool_tip.py": "class ToolTip: pass\n",
        "crypt/__init__.py": "try: from crypt._fast import NAME\nexcept ImportError: from crypt._plain import NAME\n",
        "crypt/_fast.py": "from tokenizers import __version__\nNAME = 'fast'\n", "crypt/_plain.py": "NAME = 'plain'\n",
        "events/__init__.py": "class Base:\n    def send(self, name):\n        method = f'on_{name}'\n        return type(self).__dict__.get(f'_{method}')(self)\nclass Box(Base):\n    def _on_mount(self): return 'mounted'\n",
        "formats/__init__.py": "_plugins = ['Bmp', 'Gif']\nfrom formats import core\n",
        "formats/core.py": "from . import _plugins\nOPEN = []\ndef init():\n    parent = __name__.rpartition('.')[0]\n    for p in _plugins: __import__(f'{parent}.{p}', globals(), locals(), [])\n    return OPEN\n",
        "formats/Bmp.py": "from . import core\ncore.OPEN.append('bmp')\n", "formats/Gif.py": "from . import core\ncore.OPEN.append('gif')\n",
        "config/__init__.py": "def my_exec(text, names): exec(text, names); return names\ndef get(): return my_exec('from config.defaults import *', {})['SIZE']\n",
        "config/defaults.py": "SIZE = 12\n",
        "where/__init__.py": "NAME = f'{__spec__.parent}.x', __spec__.name\n",
    }

    def test_sites(self):
        """An application of Django that holds only templates, and the folders that a library gives to a Blueprint of Flask."""
        files = {"kit/__init__.py": self.FILES["kit/__init__.py"], "bare/__init__.py": "NAME = 'bare'\n", "bare/templates/bare/a.html": "A",
                 "front/__init__.py": "", "front/views.py": "def make(blueprint): return blueprint('front', __name__, template_folder='templates', static_folder='static')\n",
                 "front/templates/front/b.html": "B", "front/static/c.css": "C",
                 "kit-1.dist-info/METADATA": "Metadata-Version: 2.1\nName: kit\nVersion: 1\n"}
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                (Path(d) / "site" / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / "site" / name).write_text(text)
            src, exe = Path(d) / "p.py", Path(d) / "p.exe"
            src.write_text("import kit, pkgutil, front.views   # django\nINSTALLED_APPS = ['bare']\nprint(kit.load(INSTALLED_APPS), pkgutil.get_data('bare', 'templates/bare/a.html'))\n"
                           "print(front.views.make(lambda *a, **k: a), pkgutil.get_data('front', 'templates/front/b.html'), pkgutil.get_data('front', 'static/c.css'))\n")
            made = subprocess.run([sys.executable, "-S", ROOT / "tests" / "alone.py", src, "-I", Path(d) / "site", "-o", exe], capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stderr)
            ran = subprocess.run([exe], capture_output=True, text=True, cwd=d)
            self.assertEqual(ran.stdout, "['bare'] b'A'\n('front', 'front.views') b'B' b'C'\n", ran.stderr)

    def test_every_way(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in self.FILES.items():
                (Path(d) / "site" / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / "site" / name).write_text(text)
            src, exe = Path(d) / "p.py", Path(d) / "p.exe"
            src.write_text("import plug, tables, crypt, events, where, config, formats\nfrom lazy import ToolTip\n"
                           "print(plug.run(), tables.get(0), tables.get(31), ToolTip.__name__, crypt.NAME, events.Box().send('mount'), where.NAME, config.get(), formats.core.init())\n")
            made = subprocess.run([sys.executable, "-S", ROOT / "tests" / "alone.py", src, "-I", Path(d) / "site", "-o", exe], capture_output=True, text=True)      # without the packages installed here, of which tokenizers may be one
            self.assertEqual(made.returncode, 0, made.stderr)
            ran = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(ran.stdout.strip(), "['first', 'second'] zero thirty-one ToolTip plain mounted ('where.x', 'where') 12 ['bmp', 'gif']", ran.stderr)


class NamesOfTheInterpreter(unittest.TestCase):
    def test_a_file_never_replaces_a_builtin_module(self):
        """CPython never looks into the folder of the program for the modules it has inside it; for the others it does."""
        with tempfile.TemporaryDirectory() as d:
            for name in ("time", "stat", "_collections", "colorsys"):
                (Path(d) / f"{name}.py").write_text("mine = True\n")
            src, exe = Path(d) / "p.py", Path(d) / "p.exe"
            src.write_text("import time, stat, _collections, colorsys\nprint([hasattr(m, 'mine') for m in (time, stat, _collections, colorsys)])\n")
            expected = subprocess.run([sys.executable, src], capture_output=True, text=True)
            made = subprocess.run([sys.executable, ROOT / "viper.py", src, "-o", exe], capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stderr)
            ran = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(expected.stdout.strip(), "[False, False, False, True]")
            self.assertEqual(ran.stdout, expected.stdout, ran.stderr)


class Size(unittest.TestCase):
    def test_common_modules_do_not_bring_the_interpreter(self):
        """eval() needs a parser and an interpreter: 10 MB that `import re` must not cost."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.py"
            p.write_text("import re, functools, enum, json, dataclasses, logging, argparse, pathlib, datetime\nprint(re.compile('a'), enum.Enum)\n")
            names = {u.name for u in compiler.translate(p)[0]}
        self.assertTrue(any("functools" in n for n in names), names)
        self.assertFalse([n for n in names if "_pyexec" in n or "_pyparse" in n])


class VisibleLocals(unittest.TestCase):
    """Functions write down their local names at every call only where eval or exec may ask for them."""
    def visible(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "prog.py"
            p.write_text(text)
            code, = [u.code for u in compiler.translate(p)[0] if "_f(const Cell" in u.code and not u.library]
            return "LocalsBy" in code

    def test_mode_of_compile(self):
        self.assertFalse(self.visible("import ast\ndef f(x):\n    return x\ndef g(s):\n    return compile(s, 'a', 'exec'), compile(s, 'a', mode='eval'), ast.parse(s, mode='eval')\ndef h(s, mode='exec'):\n    return s\nprint(f(1), g('1'))\n"))

    def test_name_of_a_builtin(self):
        self.assertTrue(self.visible("import builtins\ndef f(x):\n    return getattr(builtins, 'eval')('x')\nprint(f(1))\n"))
        self.assertTrue(self.visible("def f(x):\n    return list(map(eval, ['x']))\nprint(f(1))\n"))


class Quiet(unittest.TestCase):
    def test_common_modules_translate_without_warnings(self):
        """Whoever imports tempfile does not care about parts of the standard library that do not work yet."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.py"
            p.write_text("import tempfile, shutil, logging, warnings, zipfile, tarfile, json, argparse, subprocess, urllib.request\nprint(tempfile, shutil)\n")
            self.assertEqual(compiler.translate(p)[1], [])


@unittest.skipUnless(sys.platform == "win32", "only Windows has the unwinder of Viper")
class Exceptions(unittest.TestCase):
    def test_functions_without_code_leave_the_table(self):
        """GCC 16 makes them. With one before a function that raises, Windows does not find that function."""
        from test_packages import functions
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("def f(n):\n    if n: raise ValueError(n)\n    return f(n + 1)\ntry: f(0)\nexcept ValueError as e: print('caught', e)\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.exe"], check=True, capture_output=True)
            table = functions(d / "a.exe")
            self.assertFalse([x for x in table if x[0] == x[1]])
            data = bytearray((d / "a.exe").read_bytes())
            i = data.index(b"".join(int.to_bytes(x, 4, "little") for x in table[7]))
            data[i + 4:i + 8] = data[i:i + 4]                       # the eighth function becomes an empty one
            (d / "b.exe").write_bytes(data)
            build.drop_empty_functions(d / "b.exe")
            self.assertEqual(functions(d / "b.exe"), table[:7] + table[8:])
            self.assertEqual(subprocess.run([d / "b.exe"], capture_output=True, text=True).stdout, "caught 1\n")

    def test_many_places_take_no_more_memory(self):
        """What the unwinder remembers about an address stays, also when another address has the same place in its table."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("".join(f"def f{i}(n):\n    x = [n]\n    if n: raise ValueError(x)\n    return x\n"
                                            f"def g{i}(n):\n    try: return f{i}(n)\n    except ValueError: return {i}\n" for i in range(500)) +
                                    f"all = [{', '.join(f'g{i}' for i in range(500))}]\n"
                                    "def round():\n    for g in all: g(1)\n"
                                    "import sys\nfor i in range(20): round()\nprint('ready', flush=True); sys.stdin.readline()\n"
                                    "for i in range(1000): round()\nprint('done', flush=True); sys.stdin.readline()\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.exe"], check=True, capture_output=True)
            with subprocess.Popen([d / "a.exe"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
                sizes = []
                for word in "ready", "done":
                    self.assertEqual(p.stdout.readline().strip(), word)
                    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {p.pid}).PrivateMemorySize64"], capture_output=True, text=True)
                    sizes.append(int(r.stdout))
                    p.stdin.write("\n")
                    p.stdin.flush()
            self.assertLess(sizes[1] - sizes[0], 1_000_000)


@unittest.skipUnless(importlib.util.find_spec("jinja2"), "needs jinja2")
class Templates(unittest.TestCase):
    PROGRAM = """
import asyncio, sys
from jinja2 import DictLoader, Environment, FileSystemLoader, StrictUndefined, TemplateNotFound
from pathlib import Path
class Env(Environment):
    def _compile(self, source, filename):
        code = super()._compile(source, filename)
        unit = getattr(code, "_viper_unit", None)
        print("compiled" if type(unit).__name__ == "_Ready" else "interpreted", filename, file=sys.stderr)
        return code
env = Env(loader=FileSystemLoader(Path(__file__).parent / "templates"), autoescape=True, trim_blocks=True)
env.filters["twice"] = lambda x: x * 2
env.tests["big"] = lambda x: x > 2
env.globals["site"] = "S&S"
class User:
    name = "<Ann>"
    def hello(self, *a, **k): return f"{a} {k}"
for i in range(2): print(env.get_template("page.html").render(items=[1, 2, 3], user=User(), d={"items": 5, "k": [7]}))
print(env.get_template("macros.html").module.field("n", size=3))
t = env.from_string("{% for x in xs if x is odd %}{{ loop.index }}/{{ loop.length }}:{{ x }} {% else %}none{% endfor %}{{ xs|join('-')|upper }}")
print(t.render(xs=[1, 2, 3]), t.render(xs=[]), "".join(t.stream(xs=(5, 7))))
for source, values in (("{{ a.b.c }}", {}), ("{{ 1 // n }}", {"n": 0}), ("line\\n{% if x %}{{ x.nope() }}{% endif %}", {"x": 3}), ("{% include 'missing.html' %}", {})):
    try: print(repr(env.from_string(source).render(**values)))
    except Exception as e: print(type(e).__name__, e)
strict = Env(undefined=StrictUndefined)
try: strict.from_string("a {{ gone }}").render()
except Exception as e: print(type(e).__name__, e)
later = Env(enable_async=True, loader=DictLoader({"a": "{% for x in xs %}{{ x }},{% endfor %}"}))
async def xs():
    for i in range(3): yield i
print(asyncio.run(later.get_template("a").render_async(xs=xs())))
print(env.from_string(" ".join(["{{ made }}", "at run time"])).render(made="<1>"))
"""
    FILES = {
        "base.html": "<title>{% block title %}Site{% endblock %}</title>\n{% block body %}base{% endblock %}\n{% block foot scoped %}{{ site }}{% endblock %}",
        "macros.html": "{% macro field(name, value='', size=20) -%}<input name={{ name }} value={{ value }} size={{ size }}{{ varargs }}{{ kwargs }}>{%- endmacro %}"
                       "{% macro box(t) %}[{{ t }}: {{ caller(t) }}]{% endmacro %}",
        "part.html": "part {{ items|length }} {{ user.name }}",
        "page.html": "{% extends 'base.html' %}\n{% from 'macros.html' import field, box with context %}\n{% block title %}{{ super() }} - {{ user.name }}{% endblock %}\n"
                     "{% block body %}{% set ns = namespace(total=0) %}\n{% for i in items recursive %}<li class=\"{{ loop.cycle('odd', 'even') }}\">{{ i|twice }}{% if i is big %} big{% endif %}\n"
                     "{% set ns.total = ns.total + i %}{% if loop.last %}last{% endif %}</li>{% endfor %}\n{{ ns.total }} {{ d['items'] }} {{ d.k[0] }} {{ d.none }} {{ user.hello(1, b=2) }}\n"
                     "{{ field('a', 'b&c', x=1) }}{% call(t) box('q') %}in {{ t }}{% endcall %}{% include 'part.html' %}\n"
                     "{% filter upper %}shout{% endfilter %}{% with a = 1, b = 2 %}{{ a ~ b }}{% endwith %}{{ '<raw>'|safe }}{% raw %}{{ no }}{% endraw %}{{ 'x' if items else 'y' }}{{ 3.0 / 2 }}{{ -1 ** 2 }}{# gone #}\n{% endblock %}"}

    def test_compiled_when_building(self):
        """Templates known at build time run as C++, with the output and the errors they have in CPython; the others in the interpreter."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "templates").mkdir()
            for name, text in self.FILES.items():
                (d / "templates" / name).write_text(text, encoding="utf-8")
            (d / "a.py").write_text(self.PROGRAM, encoding="utf-8")
            env = dict(os.environ, PYTHONUTF8="1")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.exe"], check=True, capture_output=True)
            want, got = (subprocess.run(c, capture_output=True, text=True, encoding="utf-8", env=env) for c in ([sys.executable, d / "a.py"], [d / "a.exe"]))
            self.assertEqual(want.returncode, 0, want.stderr)
            self.assertEqual(got.stdout, want.stdout, got.stderr[-1500:])
            how = [x.split()[0] for x in got.stderr.splitlines()]
            self.assertEqual(how[-1], "interpreted")
            self.assertEqual(how[:-1], ["compiled"] * (len(how) - 1), got.stderr)

    def test_downloaded_jinja_does_not_run(self):
        """Code of packages that --fetch brought never runs while building; that of the installed ones does, for this."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "site" / "jinja2").mkdir(parents=True)
            (d / "site" / "jinja2" / "__init__.py").write_text(f"open({str(d / 'ran')!r}, 'w').close()\n", encoding="utf-8")
            (d / "site" / "jinja2" / "environment.py").write_text("", encoding="utf-8")
            (d / "app").mkdir()
            (d / "app" / "a.py").write_text("import jinja2.environment\nx = eval('1')\ny = '{{ x }}'\n", encoding="utf-8")
            compiler.translate(d / "app" / "a.py", [], [str(d / "site")])
            self.assertFalse((d / "ran").exists())
            with unittest.mock.patch.object(compiler.sysconfig, "get_path", lambda name, real=compiler.sysconfig.get_path: str(d / "site") if name == "purelib" else real(name)):
                compiler.translate(d / "app" / "a.py", [], [])
            self.assertTrue((d / "ran").exists())

    def test_refused_template(self):
        """A template with an error is reported when it is used, not when the program is built."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("import jinja2\ntry: jinja2.Template('{% if %}')\nexcept jinja2.TemplateSyntaxError as e: print(e)\nprint(jinja2.Template('{{ 1 }}').render())\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.exe"], check=True, capture_output=True)
            want, got = (subprocess.run(c, capture_output=True, text=True).stdout for c in ([sys.executable, d / "a.py"], [d / "a.exe"]))
            self.assertEqual(got, want)


class Standalone(unittest.TestCase):
    def test_single_file_compiles_alone(self):
        """-o x.cpp needs nothing of Viper, extensions included."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("import array, bz2, csv, ctypes, datetime, decimal, hashlib, io, itertools, json, lzma, mmap, numpy, pickle, sqlite3, subprocess, threading, xml.etree.ElementTree" + ", winreg" * (sys.platform == "win32") + "\n"
                                    "import re, socket, ssl, sys, unicodedata, zlib\n"
                                    "print(re.sub('a+', '-', 'caat'), zlib.decompress(zlib.compress(b'x')), sys.argv[1:],\n"
                                    "      unicodedata.name('a'), ssl.create_default_context().check_hostname, 'è'.encode('cp1252'))\n",
                                    encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-o", d / "a.cpp"], check=True, capture_output=True)
            src = (d / "a.cpp").read_text(encoding="utf-8")
            command = src.splitlines()[0].removeprefix("// Build with: g++ ").replace("FILE.cpp", "a.cpp").replace("-o FILE", "-o a.exe")
            r = subprocess.run([build.find_compiler(), *command.replace("-O2", "-O0").split()], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[:1500])
            out = subprocess.run([d / "a.exe", "x"], capture_output=True, text=True).stdout
            self.assertEqual(out.strip(), "c-t b'x' ['x'] LATIN SMALL LETTER A True b'\\xe8'")


class Training(unittest.TestCase):
    def make(self, d, text, *options):
        src, exe = Path(d) / "p.py", Path(d) / "out" / "p.exe"
        exe.parent.mkdir(exist_ok=True)
        src.write_text(text)
        return exe, subprocess.run([sys.executable, ROOT / "viper.py", src, "-o", exe, *options], capture_output=True, text=True, cwd=d)

    def test_the_program_runs_with_those_arguments_and_is_built_again(self):
        """Every --train is one run; what is left is only the program, which no longer counts anything."""
        with tempfile.TemporaryDirectory() as d:
            exe, r = self.make(d, "import sys, json, os\nopen('runs.txt', 'a').write(json.dumps(sys.argv[1:]) + '\\n')\nprint(sum(i * i for i in range(int(sys.argv[1]))))\n",
                               "--train", "1000 'two words'", "--train", "7")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((Path(d) / "runs.txt").read_text(), '["1000", "two words"]\n["7"]\n')
            self.assertEqual([f.name for f in exe.parent.iterdir()], ["p.exe"])
            self.assertEqual(subprocess.run([exe, "10"], capture_output=True, text=True, cwd=d).stdout, "285\n")
            self.assertEqual(sorted(f.name for f in Path(d).iterdir()), ["out", "p.py", "runs.txt"])

    def test_a_run_that_fails_is_told(self):
        with tempfile.TemporaryDirectory() as d:
            exe, r = self.make(d, "import sys\nsys.exit(3)\n", "--train", "")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("--train: the program ended with code 3", r.stderr)
            self.assertEqual(list(exe.parent.iterdir()), [])


class TrainedRuntime(unittest.TestCase):
    def test_what_it_learns_from_gives_the_same_as_cpython(self):
        with tempfile.TemporaryDirectory() as d:
            program, exe = ROOT / "runtime" / "train.py", Path(d) / "train.exe"
            r = subprocess.run([sys.executable, ROOT / "viper.py", program, "-o", exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(*(subprocess.run(c, capture_output=True, text=True, check=True).stdout for c in ([exe], [sys.executable, program])))

    def test_without_training_it_is_the_plain_one(self):
        """Where new programs cannot run, for example."""
        made = []

        def plain(cxx, source, deps, profile=None):
            made.append(profile)
            f = Path(d) / "plain.o"
            f.write_text("plain")
            return f
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d, VIPER_TRAINED="1", VIPER_CXXFLAGS=""), \
                unittest.mock.patch.object(build, "link", side_effect=build.BuildError("refused")) as link, unittest.mock.patch.object(build, "cached_object", plain), contextlib.redirect_stderr(io.StringIO()) as said:
            for _ in range(2):
                self.assertEqual(build.runtime_object(build.find_compiler()).read_text(), "plain")
        if b"clang" not in build.compiler_id(build.find_compiler()):
            self.assertEqual((link.call_count, made), (1, [None]))
            self.assertIn("refused", said.getvalue())


class ManyValues(unittest.TestCase):
    def test_more_than_the_bits_of_a_number(self):
        """In libraries a call says with a bit for each argument whether it is given away: with 100 of them there is no bit left."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "libs").mkdir()
            n = 100
            each = lambda text: ", ".join(text.format(i) for i in range(n))
            (d / "libs" / "big.py").write_text(
                "import gc\nalive = []\nclass K:\n    n = 0\n    def __init__(self, i): self.i = i; K.n += 1\n    def __del__(self): K.n -= 1\n    def __str__(self): return str(self.i)\n    def m(self, *a, **k): return [x.i for x in a], [(q, x.i) for q, x in k.items()]\n"
                "def f(*a, **k): return [x.i for x in a], [(q, x.i) for q, x in k.items()]\n"
                f"def go():\n    l = [{each('K({})')}]\n    t = ({each('K({})')},)\n    x = K(0)\n"
                f"    print([v.i for v in l] == list(range({n})), [v.i for v in t] == list(range({n})), K.n)\n"
                f"    print(f({each('K({})')}), f({each('a{0}=K({0})')}), x.m({each('K({})')}), x.m({each('a{0}=K({0})')}))\n"
                f"    print(f'{''.join('{K(%d)}-' % i for i in range(n))}', K.n)\n"
                "go()\ngc.collect()\nprint(K.n)\n")
            (d / "a.py").write_text("import big\n")
            want = subprocess.run([sys.executable, d / "a.py"], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(d / "libs")}).stdout
            for flags in ("", "-O0"):
                made = subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "libs", "-o", d / "a.exe"], capture_output=True, text=True, env={**os.environ, "VIPER_CXXFLAGS": flags})
                self.assertEqual(made.returncode, 0, made.stderr)
                got = subprocess.run([d / "a.exe"], capture_output=True, text=True)
                self.assertEqual(got.stdout, want, got.stderr)



class MissingHalf(unittest.TestCase):
    def test_who_tries_a_package_goes_on_without_it(self):
        """The compiled part that is missing can be deep in the package: importing the package fails all the same, and the program has its other way."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            inner = d / "site-packages" / "fastpkg" / "parser"
            inner.mkdir(parents=True)
            (d / "site-packages" / "fastpkg-1.0.dist-info").mkdir()
            (d / "site-packages" / "fastpkg" / "__init__.py").write_text("from . import parser\nfrom .parser import Parser\n", encoding="utf-8")
            (inner / "__init__.py").write_text("from .parser import Parser\n", encoding="utf-8")
            (inner / f"parser{importlib.machinery.EXTENSION_SUFFIXES[0]}").write_bytes(b"")
            (d / "a.py").write_text("try:\n    import fastpkg\n    print('there', fastpkg.Parser)\nexcept ImportError as e:\n    print('the other way')\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "the other way\n", got.stderr)


class ReachedByName(unittest.TestCase):
    def test_a_name_with_an_underscore_put_before(self):
        """Functions of a package that nothing names are left out; not those whose name is made of another one."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "site-packages" / "padded").mkdir(parents=True)
            (d / "site-packages" / "padded-1.0.dist-info").mkdir()
            (d / "site-packages" / "padded" / "__init__.py").write_text(
                "def pad(name, old):\n    return '_{}'.format(name) if name in old else name\n\n\n"
                "class Request:\n    def __getattr__(self, name):\n        return self.__getattribute__(pad(name, ['prepare_body']))\n\n"
                "    def _prepare_body(self, n=0):\n        return 'prepared', n\n\n    def _never(self):\n        return 1\n", encoding="utf-8")
            (d / "a.py").write_text("import padded\nprint(padded.Request().prepare_body())\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "('prepared', 0)\n", got.stderr)

    def test_a_table_next_to_a_hidden_getattr(self):
        """{"Name": "module"} of a package whose __getattr__ is hidden from type checkers."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "site-packages" / "lazies").mkdir(parents=True)
            (d / "site-packages" / "lazies-1.0.dist-info").mkdir()
            (d / "site-packages" / "lazies" / "__init__.py").write_text(
                "from importlib import import_module\nimport typing\n_EXPORTS = {'Shape': '_shapes', 'Never': '_never'}\n\nif not typing.TYPE_CHECKING:\n    def __getattr__(name):\n"
                "        if name in _EXPORTS:\n            return getattr(import_module(f'.{_EXPORTS[name]}', __name__), name)\n        raise AttributeError(name)\n", encoding="utf-8")
            (d / "site-packages" / "lazies" / "_shapes.py").write_text("class Shape:\n    sides = 4\n", encoding="utf-8")
            (d / "site-packages" / "lazies" / "_never.py").write_text("class Never:\n    pass\n", encoding="utf-8")
            (d / "a.py").write_text("from lazies import Shape\nprint(Shape.sides)\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "4\n", got.stderr)

    def test_a_name_whose_points_become_underscores(self):
        """A method called for the text "socket.opened", as the consumers of channels do."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "site-packages" / "consumers").mkdir(parents=True)
            (d / "site-packages" / "consumers-1.0.dist-info").mkdir()
            (d / "site-packages" / "consumers" / "__init__.py").write_text(
                "class Consumer:\n    def dispatch(self, message):\n        name = message['type'].replace('.', '_')\n        return getattr(self, name)(message)\n\n"
                "    def socket_opened(self, message):\n        return 'opened', len(message)\n\n    def socket_other(self, message):\n        return 1\n", encoding="utf-8")
            (d / "a.py").write_text("import consumers\nprint(consumers.Consumer().dispatch({'type': 'socket.opened'}))\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "('opened', 1)\n", got.stderr)

    def test_data_above_the_module(self):
        """Path(__file__).parent.parent / "units.txt", which names another file in the same folder."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            pkg = d / "site-packages" / "measures"
            (pkg / "deep").mkdir(parents=True)
            (pkg / "tables").mkdir()
            (pkg / "unused").mkdir()
            (d / "site-packages" / "measures-1.0.dist-info").mkdir()
            (pkg / "__init__.py").write_text("from .deep.reader import read, table\n", encoding="utf-8")
            (pkg / "deep" / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "units.txt").write_text("more.txt", encoding="utf-8")
            (pkg / "more.txt").write_text("metre", encoding="utf-8")
            (pkg / "tables" / "t.dat").write_text("table", encoding="utf-8")
            (pkg / "unused" / "u.dat").write_text("never read", encoding="utf-8")
            (pkg / "deep" / "reader.py").write_text(
                "import os.path\nfrom pathlib import Path\n\ndef read():\n    here = Path(__file__).parent.parent / 'units.txt'\n    return (here.parent / here.read_text()).read_text()\n\n"
                "def table():\n    with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'tables', 't.dat')) as f:\n        return f.read()\n", encoding="utf-8")
            (pkg / "deep" / "other.py").write_text("name = __file__\n", encoding="utf-8")         # looks at no folder: nothing above may come in
            (d / "private.txt").write_text("a private file", encoding="utf-8")
            (d / "site-packages" / "beside.txt").write_text("a private file", encoding="utf-8")
            (pkg / "far.py").write_text("import os.path\nhere = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))\n", encoding="utf-8")
            (d / "a.py").write_text("import measures.deep.other, measures.far\nfrom measures import read, table\nprint(read(), table())\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "metre table\n", got.stderr)
            self.assertNotIn(b"never read", (d / "a.exe").read_bytes())
            self.assertNotIn(b"a private file", (d / "a.exe").read_bytes())

    def test_data_of_the_package_that_asks(self):
        """A module of a package that reads the data of whoever calls it."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            top = d / "site-packages" / "datapkg"
            (top / "tools").mkdir(parents=True)
            (top / "part").mkdir()
            (d / "site-packages" / "datapkg-1.0.dist-info").mkdir()
            (top / "__init__.py").write_text("", encoding="utf-8")
            (top / "tools" / "__init__.py").write_text("import importlib.resources\n\n\ndef load(name, package):\n    return importlib.resources.read_text(package, name + '.json')\n", encoding="utf-8")
            (top / "part" / "__init__.py").write_text("from datapkg.tools import load\nword = load('one', __package__)\n", encoding="utf-8")
            (top / "part" / "one.json").write_text("[1]", encoding="utf-8")
            (d / "a.py").write_text("import datapkg.part\nprint(datapkg.part.word)\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            (top / "part" / "one.json").unlink()
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "[1]\n", got.stderr)

    def test_names_loaded_by_a_helper(self):
        """load_lazily(globals(), {"module": ("Name",)}) in a package: only the modules whose names are used are there."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            top = d / "site-packages" / "lazypkg"
            top.mkdir(parents=True)
            (d / "site-packages" / "lazypkg-1.0.dist-info").mkdir()
            (top / "helper.py").write_text(
                "import importlib\n\n\ndef load_lazily(scope, modules):\n    names = {n: m for m, x in modules.items() for n in x}\n\n"
                "    def load(name):\n        if name not in names:\n            raise AttributeError(name)\n"
                "        return getattr(importlib.import_module(f\"{scope['__name__']}.{names[name]}\"), name)\n    scope['__getattr__'] = load\n", encoding="utf-8")
            (top / "__init__.py").write_text("from lazypkg.helper import load_lazily\nload_lazily(globals(), {'first_part': ('FirstThing',), 'second_part': ('SecondThing',)})\n", encoding="utf-8")
            (top / "first_part.py").write_text("class FirstThing:\n    word = 'one'\n", encoding="utf-8")
            (top / "second_part.py").write_text("class SecondThing:\n    word = 'the other one'\n", encoding="utf-8")
            (d / "a.py").write_text("from lazypkg import FirstThing\nprint(FirstThing.word)\n", encoding="utf-8")
            subprocess.run([sys.executable, ROOT / "viper.py", d / "a.py", "-I", d / "site-packages", "-o", d / "a.exe"], check=True, capture_output=True)
            got = subprocess.run([d / "a.exe"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(got.stdout, "one\n", got.stderr)
            self.assertNotIn(b"the other one", (d / "a.exe").read_bytes())


if __name__ == "__main__":
    unittest.main()
