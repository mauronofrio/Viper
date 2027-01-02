"""Tests of --fetch against a local folder of packages, without network: python tests/test_fetch.py"""
import hashlib
import importlib.machinery
import os
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def wheel(folder, name, version, files, needs=()):
    info = f"{name}-{version}.dist-info"
    meta = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n" + "".join(f"Requires-Dist: {n}\n" for n in needs)
    with zipfile.ZipFile(folder / f"{name}-{version}-py3-none-any.whl", "w") as z:
        for path, text in files.items():
            z.writestr(path, text)
        z.writestr(f"{info}/METADATA", meta)
        z.writestr(f"{info}/WHEEL", "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr(f"{info}/RECORD", "")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "wheels").mkdir()
        (self.dir / "app").mkdir()
        w = self.dir / "wheels"
        for v in ("1.0", "2.0"):
            wheel(w, "vipertest_shout", v, {"vipertest_shout/__init__.py":
                  f"from vipertest_dep import up\nversion = '{v}'\ndef shout(s): return up(s) + '!'\n"}, ["vipertest_dep"])
        wheel(w, "vipertest_dep", "1.0", {"vipertest_dep.py": "def up(s): return s.upper()\n"})
        wheel(w, "pyusb", "9.0", {"usb/__init__.py": "name = 'fake usb'\n"})

    def viper(self, code, *options, requirements=None, before="", alone=False):
        app = self.dir / "app" / "main.py"
        app.write_text(code, encoding="utf-8")
        if requirements is not None:
            (app.parent / "requirements.txt").write_text(requirements, encoding="utf-8")
        env = dict(os.environ, PIP_NO_INDEX="1", PIP_FIND_LINKS=str(self.dir / "wheels"), PIP_CONFIG_FILE=os.devnull,
                   VIPER_FETCH_DIR=str(self.dir / "fetched"))
        start = ["-S", ROOT / "tests" / "alone.py"] if alone else [ROOT / "viper.py"] if not before else ["-c", f"import sys; sys.path.insert(0, {str(ROOT)!r}); sys.argv[0] = 'viper.py'; {before}; import viper; sys.exit(viper.main())"]
        return subprocess.run([sys.executable, *start, app, *options, "--run"], capture_output=True, text=True, env=env)


class Fetch(Base):
    def test_downloads_the_package_and_what_it_needs(self):
        r = self.viper("import vipertest_shout as v\nprint(v.shout('hi'), v.version)\n", "--fetch")
        self.assertEqual((r.stdout, r.returncode), ("HI! 2.0\n", 0), r.stderr)
        self.assertIn("vipertest_shout 2.0", r.stderr)
        self.assertIn("vipertest_dep 1.0", r.stderr)

    def test_does_not_download_unless_asked(self):
        r = self.viper("import vipertest_shout\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--fetch", r.stderr)
        self.assertFalse((self.dir / "fetched").exists())

    def test_requirements_choose_the_version(self):
        r = self.viper("import vipertest_shout\nprint(vipertest_shout.version)\n", "--fetch",
                       requirements="# comment\nother>=3\nVipertest-Shout == 1.0  # pinned\n")
        self.assertEqual(r.stdout, "1.0\n", r.stderr)

    def digest(self, name): return "--hash=sha256:" + hashlib.sha256((self.dir / "wheels" / f"{name}-py3-none-any.whl").read_bytes()).hexdigest()

    SHOUT = "import vipertest_shout as v, vipertest_dep\nprint(v.version, vipertest_dep.up('x'))\n"

    def test_requirements_choose_the_version_of_what_a_package_needs(self):
        wheel(self.dir / "wheels", "vipertest_dep", "2.0", {"vipertest_dep.py": "def up(s): return 'new'\n"})
        code = "import vipertest_shout as v\nprint(v.shout('x'))\n"
        self.assertEqual(self.viper(code, "--fetch").stdout, "new!\n")
        self.assertEqual(self.viper(code, "--fetch", requirements="vipertest_dep==1.0\n").stdout, "X!\n")

    def test_requirements_markers_continuations_and_other_files(self):
        (self.dir / "app" / "base.txt").write_text("vipertest_shout==1.0\n")
        for text in ("vipertest_shout==2.0; python_version < '3'\nvipertest_shout==1.0; python_version >= '3'\n",
                     "vipertest_shout \\\n  ==1.0\n", "-r base.txt\n", "--requirement=base.txt\n", "vipertest_shout (==1.0)\n"):
            r = self.viper(self.SHOUT, "--fetch", requirements=text)
            self.assertEqual(r.stdout, "1.0 X\n", text + r.stderr)

    def test_requirements_hashes_are_checked(self):
        shout, dep = self.digest("vipertest_shout-1.0"), self.digest("vipertest_dep-1.0")
        r = self.viper(self.SHOUT, "--fetch", requirements=f"vipertest_shout==1.0 \\\n    {shout}\nvipertest_dep==1.0 {dep}\n")
        self.assertEqual(r.stdout, "1.0 X\n", r.stderr)
        for text in (f"vipertest_shout==1.0 {dep}\nvipertest_dep==1.0 {dep}\n", f"vipertest_shout==1.0 {shout}\n"):
            r = self.viper(self.SHOUT, "--fetch", requirements=text)
            self.assertNotEqual(r.returncode, 0, text)
            self.assertIn("hash", r.stderr.lower())
            self.assertNotIn("Traceback", r.stderr)

    def test_requirements_that_are_not_understood_are_reported(self):
        r = self.viper(self.SHOUT, "--fetch", requirements="--index-url https://example.invalid/simple\n-e ./here\nvipertest_shout==1.0\n")
        self.assertEqual(r.stdout, "1.0 X\n", r.stderr)
        self.assertIn("--index-url", r.stderr)
        self.assertIn("-e ./here", r.stderr)
        r = self.viper(self.SHOUT, "--fetch", requirements="vipertest_shout @ https://example.invalid/a.whl\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("example.invalid", r.stderr)

    def test_a_damaged_download_is_not_used(self):
        self.assertEqual(self.viper(self.SHOUT, "--fetch").stdout, "2.0 X\n")
        for how in (lambda f: f.write_text("def up(s): return 'changed'\n"), lambda f: f.unlink()):
            for f in (self.dir / "fetched").rglob("vipertest_dep.py"):
                how(f)
            r = self.viper(self.SHOUT, "--fetch")
            self.assertEqual(r.stdout, "2.0 X\n", r.stderr)

    def test_new_versions_are_looked_for(self):
        self.assertEqual(self.viper(self.SHOUT, "--fetch").stdout, "2.0 X\n")
        wheel(self.dir / "wheels", "vipertest_shout", "3.0", {"vipertest_shout.py": "version = '3.0'\n"})
        self.assertEqual(self.viper(self.SHOUT, "--fetch").stdout, "2.0 X\n")         # just downloaded
        def older():
            for d in (self.dir / "fetched").iterdir():
                os.utime(d, (time.time() - 10 * 86400,) * 2)
        older()
        self.assertEqual(self.viper(self.SHOUT, "--fetch").stdout, "3.0 X\n")
        older()
        (self.dir / "wheels").rename(self.dir / "gone")                               # no network: what is here still serves
        r = self.viper(self.SHOUT, "--fetch")
        self.assertEqual(r.stdout, "3.0 X\n", r.stderr)
        self.assertIn("could not look for new versions", r.stderr)

    def test_package_with_another_name_and_several_packages(self):
        r = self.viper("import vipertest_dep, usb\nprint(usb.name, vipertest_dep.up('x'))\n", "--fetch")
        self.assertEqual(r.stdout, "fake usb X\n", r.stderr)

    def test_unknown_package(self):
        r = self.viper("import vipertest_nothing\n", "--fetch")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("vipertest_nothing", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_guarded_import_is_not_downloaded(self):
        r = self.viper("try:\n    import vipertest_shout\nexcept ImportError:\n    print('without')\n", "--fetch")
        self.assertEqual(r.stdout, "without\n", r.stderr)


class Gaps(Base):
    """Packages that import something Viper cannot provide."""
    def package(self, **files):
        wheel(self.dir / "wheels", "vipertest_gap", "1.0", {f"vipertest_gap/{k}.py": v for k, v in files.items()})

    def test_data_files_named_by_a_module_in_a_folder(self):
        wheel(self.dir / "wheels", "vipertest_gap", "1.0", {"vipertest_gap/__init__.py": "", "vipertest_gap/data/v1/a.json": "[1]", "vipertest_gap/sub/__init__.py": "", "vipertest_gap/sub/utils.py":
              "from importlib.resources import as_file, files\ndef load():\n    with as_file(files('vipertest_gap') / 'data/v1/a.json') as p: pass\n    return open(p).read()\n"})
        r = self.viper("from vipertest_gap.sub import utils\nprint(utils.load())\n", "--fetch")
        self.assertEqual(r.stdout, "[1]\n", r.stderr)

    def test_module_that_cannot_be_translated_matters_only_if_used(self):
        self.package(__init__="import _tkinter, _symtable\nkept = _tkinter.TclError\nfrom _tkinter import create\n"
                              "def ok(): return 'fine'\ndef bad(): return _symtable.symtable()\ndef worse(): return create()\ndef shown(): return f'{create}'\n")
        r = self.viper("import vipertest_gap as g\nprint(g.ok())\nfor f in (g.bad, g.worse, g.shown):\n    try: f()\n"
                       "    except ImportError as e: print(e)\n", "--fetch")
        self.assertEqual(r.stdout, "fine\n'_symtable.symtable' is needed here, but Viper cannot translate that module\n"
                                   + "'_tkinter.create' is needed here, but Viper cannot translate that module\n" * 2, r.stderr)
        self.assertIn("_symtable", r.stderr)

    def test_missing_compression_modules_fail_at_import(self):
        """Without the libraries on this machine: tarfile, zipfile and shutil look for them in a try, and do without."""
        r = self.viper("import tarfile, io\nb = io.BytesIO()\nt = tarfile.open(fileobj=b, mode='w')\nt.close()\nprint(tarfile.open(fileobj=io.BytesIO(b.getvalue())).getnames())\n"
                       "try: tarfile.open('x.tar.bz2', 'w:bz2')\nexcept tarfile.CompressionError as e: print(e)\n",
                       before="import build; build.has_header = lambda name: False")
        self.assertEqual(r.stdout, "[]\nbz2 module is not available\n", r.stderr)

    def test_module_not_installed_is_an_import_error(self):
        self.package(__init__="try:\n    from . import extra\nexcept ImportError as e:\n    extra = str(e)\n",
                     extra="import vipertest_not_installed\nclass A(vipertest_not_installed.B): pass\n")
        r = self.viper("import vipertest_gap\nprint(vipertest_gap.extra)\n", "--fetch")
        self.assertEqual(r.stdout, "No module named 'vipertest_not_installed'\n", r.stderr)

    def test_six_moves(self):
        self.package(__init__="from six.moves import urllib, range, StringIO, reduce as r\nfrom six.moves.urllib.parse import quote\n"
                              "def f(): return r(lambda a, b: a + b, range(4)), quote('a b'), StringIO('x').read(), urllib.parse.unquote('%41')\n")
        r = self.viper("import vipertest_gap\nprint(vipertest_gap.f())\n", "--fetch")
        self.assertEqual(r.stdout, "(6, 'a%20b', 'x', 'A')\n", r.stderr)

    def test_data_file(self):
        self.package(__init__="import pkgutil\ntext = pkgutil.get_data('vipertest_gap', 'list.txt').decode()\n", words="'w'\n")
        with zipfile.ZipFile(self.dir / "wheels" / "vipertest_gap-1.0-py3-none-any.whl", "a") as z:
            z.writestr("vipertest_gap/list.txt", "uno due")
        r = self.viper("import vipertest_gap\nprint(vipertest_gap.text)\n", "--fetch")
        self.assertEqual(r.stdout, "uno due\n", r.stderr)

    def test_package_metadata(self):
        self.package(__init__="from importlib import metadata\ndef plugins(): return {e.name: e.load()() for e in metadata.entry_points(group='gap.plugins')}\n",
                     plug="def hello(): return 'hello'\n")
        with zipfile.ZipFile(self.dir / "wheels" / "vipertest_gap-1.0-py3-none-any.whl", "a") as z:
            z.writestr("vipertest_gap-1.0.dist-info/entry_points.txt", "[gap.plugins]\none = vipertest_gap.plug:hello\n")
        r = self.viper("import vipertest_gap, vipertest_gap.plug\nfrom importlib.metadata import version, metadata, PackageNotFoundError, packages_distributions\n"
                       "print(version('vipertest-GAP'), metadata('vipertest_gap')['Name'], vipertest_gap.plugins(), packages_distributions())\n"
                       "try: version('nothing')\nexcept PackageNotFoundError as e: print(e, e.name)\n", "--fetch")
        self.assertEqual(r.stdout, "1.0 vipertest_gap {'one': 'hello'} {'vipertest_gap': ['vipertest_gap']}\nNo package metadata was found for nothing nothing\n", r.stderr)

    def test_modules_named_in_strings(self):
        """Frameworks are told by name what to load: "package.module", "package.module.Class", the "base" module of a package."""
        self.package(__init__="from importlib import import_module\nDEFAULT = 'vipertest_gap.first.make'\ndef load(path):\n    m, _, a = path.rpartition('.')\n    return getattr(import_module(m), a)()\n"
                              "def base(name): return import_module('%s.base' % name).NAME\n",
                     first="def make(): return 'first'\n", second="def make(): return 'second'\n", third="def make(): return 'third'\n")
        with zipfile.ZipFile(self.dir / "wheels" / "vipertest_gap-1.0-py3-none-any.whl", "a") as z:
            z.writestr("vipertest_gap/db/__init__.py", "")
            z.writestr("vipertest_gap/db/base.py", "NAME = 'db'\n")
        (self.dir / "app" / "mine.py").write_text("def make(): return 'mine'\n", encoding="utf-8")
        r = self.viper("import vipertest_gap as g\nprint(g.load(g.DEFAULT), g.load('vipertest_gap.second.make'), g.load('mine.make'), g.base('vipertest_gap.db'))\n"
                       "try: g.load('vipertest_gap.' + 'third.make')\nexcept ModuleNotFoundError as e: print(e)\n", "--fetch")
        self.assertEqual(r.stdout, "first second mine db\nNo module named 'vipertest_gap.third'\n", r.stderr)

    def test_methods_named_at_run_time(self):
        """getattr(self, "visit" + kind): the methods that only such a name reaches are kept, the others say that they are missing."""
        self.package(__init__="class A:\n    def run(self, kind): return getattr(self, 'visit' + kind)()\n    def check(self, a, b):\n        name = '_{0}_{1}'.format(a, b)\n        return getattr(self, name)()\n"
                              "    def visitTag(self): return 'tag'\n    def _is_ok(self): return 'ok'\n    def other(self): return 'other'\n",
                     more="class B:\n    def go(self, name): return getattr(self, name)()\n    def left(self): return 'left'\n")
        r = self.viper("import vipertest_gap as g, vipertest_gap.more\na = g.A()\nprint(a.run('Tag'), a.check('is', 'ok'), vipertest_gap.more.B().go('le' + 'ft'))\n"
                       "try: getattr(a, 'oth' + 'er')()\nexcept NotImplementedError as e: print(str(e)[:41])\n", "--fetch")
        self.assertEqual(r.stdout, "tag ok left\nthe library function other() was left out\n", r.stderr)

    def test_names_with_a_colon_and_compiled_packages(self):
        """"package.module:Class" names a module too; a package that is only its compiled half is as one that is not there."""
        self.package(__init__="import importlib\nTABLE = {'fast': 'vipertest_gap.fast:Loop'}\ndef load(k):\n    m, _, n = TABLE[k].partition(':')\n    return getattr(importlib.import_module(m), n)\n"
                              "try:\n    from tokenizers import dumps\n    has = True\nexcept ModuleNotFoundError as e:\n    has = e.name\n",
                     fast="class Loop:\n    kind = 'fast loop'\n")
        r = self.viper("import vipertest_gap as g\nprint(g.load('fast').kind, g.has)\n", "--fetch", alone=True)      # without the packages installed here, of which tokenizers may be one
        self.assertEqual(r.stdout, "fast loop tokenizers\n", r.stderr)

    def test_folder_of_installed_packages(self):
        """-I with a folder made by pip install --target: its modules are a library's, so the odd import in them does not stop the build."""
        site = self.dir / "site"
        site.mkdir()
        (site / "vipertest_lib-1.0.dist-info").mkdir()
        (site / "vipertest_lib.py").write_text("import sys\nNEW = sys.version_info >= (3, 99)\nif NEW:\n    import vipertest_future\ndef f(): return 'ok'\n", encoding="utf-8")
        r = self.viper("import vipertest_lib\nprint(vipertest_lib.f())\n", "-I", site)
        self.assertEqual((r.stdout, r.returncode), ("ok\n", 0), r.stderr)

    def test_a_module_that_is_all_in_c_asks_for_its_sources(self):
        """Without them it is not a missing package: pip has nothing to add."""
        site, sources = self.dir / "site", self.dir / "sources"
        (site / "ujson-99.0.0.dist-info").mkdir(parents=True)
        (site / ("ujson" + importlib.machinery.EXTENSION_SUFFIXES[0])).write_bytes(b"")
        with unittest.mock.patch.dict(os.environ, VIPER_SOURCES=str(sources), PYTHONPATH=str(site)):         # Python itself finds it too
            r = self.viper("import ujson\n", "-I", site)
            self.assertIn("'ujson' is written in C, and its sources are not here (ujson 99.0.0)\nUse --fetch", r.stderr)
            r = self.viper("import ujson\n", "-I", site, "--fetch", before="import cmodules; cmodules.download = lambda *a: sys.exit(f'sources of {a}')")
            self.assertIn("sources of ('ujson', '99.0.0')", r.stderr)

    def test_data_files_of_the_standard_library_are_left_out(self):
        sys.path.insert(0, str(ROOT))
        import compiler
        app = self.dir / "app" / "main.py"
        app.write_text("import subprocess, importlib.machinery\n", encoding="utf-8")
        c = compiler.Compiler(app)
        c.compile()
        self.assertEqual(c.resources, {})


if __name__ == "__main__":
    unittest.main()
