"""Tests of the build cache: python tests/test_build.py"""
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
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, VIPER_CACHE=d):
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
                env = dict(os.environ, TEMP=str(top / "tmp"), TMP=str(top / "tmp"), TMPDIR=str(top / "tmp"), PYTHONUTF8="1", VIPER_CACHE=str(top / "cache"))
                r = subprocess.run([sys.executable, ROOT / "viper.py", top / f"{name}.py", "--run"], capture_output=True, text=True, encoding="utf-8", env=env)
                self.assertEqual((r.returncode, r.stdout), (0, "ok\n"), r.stderr)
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


class Size(unittest.TestCase):
    def test_common_modules_do_not_bring_the_interpreter(self):
        """eval() needs a parser and an interpreter: 10 MB that `import re` must not cost."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.py"
            p.write_text("import re, functools, enum, json, dataclasses, logging, argparse, pathlib, datetime\nprint(re.compile('a'), enum.Enum)\n")
            names = {u.name for u in compiler.translate(p)[0]}
        self.assertTrue(any("functools" in n for n in names), names)
        self.assertFalse([n for n in names if "_pyexec" in n or "_pyparse" in n])


class Quiet(unittest.TestCase):
    def test_common_modules_translate_without_warnings(self):
        """Whoever imports tempfile does not care about parts of the standard library that do not work yet."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.py"
            p.write_text("import tempfile, shutil, logging, warnings, zipfile, tarfile, json, argparse, subprocess, urllib.request\nprint(tempfile, shutil)\n")
            self.assertEqual(compiler.translate(p)[1], [])


@unittest.skipUnless(sys.platform == "win32", "only Windows has the unwinder of Viper")
class Exceptions(unittest.TestCase):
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


class Standalone(unittest.TestCase):
    def test_single_file_compiles_alone(self):
        """-o x.cpp needs nothing of Viper, extensions included."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("import bz2, csv, ctypes, datetime, decimal, hashlib, io, itertools, json, lzma, mmap, numpy, pickle, sqlite3, subprocess, threading, winreg, xml.etree.ElementTree\n"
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


if __name__ == "__main__":
    unittest.main()
