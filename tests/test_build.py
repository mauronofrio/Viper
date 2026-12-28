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


class Standalone(unittest.TestCase):
    def test_single_file_compiles_alone(self):
        """-o x.cpp needs nothing of Viper, extensions included."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "a.py").write_text("import re, socket, ssl, sys, unicodedata, zlib\n"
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
