# Viper 🐍➡️⚡

Viper compiles ordinary Python programs, **and the modules they import**, to a single native executable through
C++20. No annotations, no Python on the target machine. The priority is getting the same result as CPython;
speed comes second.

```bash
python viper.py app.py              # builds app.exe (app on Linux)
python viper.py app.py --run a b    # builds and runs with arguments "a b"
python viper.py app.py -o out.cpp   # writes one self-contained C++ file instead
python viper.py app.py -I libdir    # extra folder to search for modules
python viper.py app.py --fetch      # downloads imported packages that are not installed
```

**Requirements**: Python 3.10+ and g++ with C++20; development files of OpenSSL, zlib, bzip2 and xz for programs that use them.
Developed with g++ 15 (MSYS2) and Python 3.13 on Windows. **Linux is untested.**

## Comparison

Seconds, lower is better. The Python source is the same for the first three columns; the others are hand-written.

| Program | CPython 3.13 | **Viper** | Nuitka 4.4 | Node.js 24 | Go 1.25 | C++ `-O2` |
|---|---:|---:|---:|---:|---:|---:|
| `fib`: recursive calls | 0.82 | **0.17** | 0.91 | 0.10 | 0.04 | 0.01 |
| `loops`: integer arithmetic | 1.51 | **0.09** | 1.41 | 0.48 | 0.07 | 0.07 |
| `nbody`: objects and floats | 0.56 | **0.19** | 0.89 | 0.04 | 0.02 | 0.01 |
| `words`: strings and dicts | 0.34 | **0.18** | 0.35 | 0.20 | 0.07 | 0.10 |

Ryzen 9 7950X, Windows 11, best of 10 runs, start-up included; the Nuitka column comes from an earlier run on the same machine. Repeat with `python benchmarks/run.py`.
Numeric code gains the most; code made of objects, strings and dicts runs 1.5 to 3 times as fast as in CPython.
What CPython writes in C is not always faster here: `Decimal`, `datetime`, `io.StringIO`, `struct` and regular expressions can take 2 to 10 times as long.

### Flask and Django

**They answer more slowly than in CPython, for now**, but start 4 to 5 times as fast. Requests per second, higher is better:

| | Flask, CPython | **Flask, Viper** | Django, CPython | **Django, Viper** |
|---|---:|---:|---:|---:|
| HTML page with 50 rows, no network | 4143 | **1382** | 985 | **381** |
| JSON with 20 rows, no network | 9326 | **4486** | 4271 | **2460** |
| HTML page, development server | 455 | **353** | 498 | **277** |
| JSON, development server | 469 | **440** | 755 | **621** |
| Start, first two answers, exit | 0.26 s | **0.06 s** | 0.46 s | **0.09 s** |
| Memory after 3000 requests | 26 MB | **36 MB** | 46 MB | **52 MB** |

Django reads its rows from SQLite; the server gets 8 requests at a time. After 9000 requests memory is still at the same level. Most of the
time goes into `Decimal`, which CPython has in C, and into Jinja templates, which are interpreted while the program runs. Repeat with `python benchmarks/web.py`.

| | Viper | Nuitka | PyInstaller | Go, C++ |
|---|---|---|---|---|
| Input | Python | Python | Python | rewrite by hand |
| Result | one native file | native code + Python runtime | bundled interpreter | one native file |
| Python compatibility | [large subset](#limits) | nearly full | full | none |
| C extensions | [`numpy`, rewritten](#numpy); no others | yes | yes | no |

If you need full compatibility or other C extensions today, use Nuitka or PyInstaller.

## Modules

Imports are looked up next to your program and in `-I` folders, then in `pylib/` (Viper's versions of modules that
CPython writes in C), then among the installed packages and the standard library.

With `--fetch`, packages that are missing come from PyPI through pip, with what they need. The versions are those of
`requirements.txt` next to the program, if there is one. Only wheels are accepted, so no package code runs on your
machine while building; still, check the spelling of what you import, because a misspelled name may belong to a stranger's
package. Nothing is installed in your Python.

- **Packages tried** with small programs, comparing the output with CPython: `flask`, `django`, `requests`, `httpx`, `urllib3`, `tornado`, `starlette`, `websockets`, `h11`,
  `dnspython`, `SQLAlchemy`, `openpyxl`, `fpdf2`, `docutils`, `Pygments`, `Markdown`, `markdown-it-py`, `jinja2`, `beautifulsoup4`, `rich`, `typer`,
  `click`, `tqdm`, `attrs`, `pluggy`, `tenacity`, `cachetools`, `PyYAML`, `tomlkit`, `toml`, `python-dotenv`, `python-dateutil`, `packaging`, `rsa`,
  `m3u8`, `segno`, `narwhals`, `tabulate`, `humanize`, `python-slugify`, `inflection`, `more-itertools`, `sortedcontainers`.
- **Flask and Django**: templates, static files and translations are put inside the executable, so one file is enough. Tried with a Django project that uses
  the ORM on SQLite, migrations, forms, sessions, the admin and `runserver`: same output as CPython. Executables take 80 to 95 MB (Flask: 50 to 60).
  See their [speed](#flask-and-django).
- **Standard library**: most of it, often CPython's own Python files translated (`typing`, `enum`, `dataclasses`, `decimal`, `asyncio`, `email`,
  `xml`, `logging`, `argparse`...) on top of native parts written for Viper (`socket`, `ssl`, `zlib`, `bz2`, `lzma`, `hashlib`, `mmap`, `winreg`...).
- `eval`, `exec`, `compile` and `ast` work: programs that use them get a Python parser and interpreter, also translated to C++ (about 4 MB more).
- `sqlite3` works through the SQLite library already in Windows 10 and later (`libsqlite3` on Linux); authorizers, tracing, blobs and window functions written in Python are missing.
- `threading`, `queue`, `concurrent.futures` with threads: one thread at a time runs Python code, as in CPython, so threads
  help programs that wait, not those that compute. `multiprocessing` does not work.
- `asyncio`: tasks, streams, servers, UDP, child processes. On Windows every loop uses `select()`; named pipes are missing.
- `subprocess` and `os.popen` work on Windows only, for now.
- `ctypes`: types, structures, calls and callbacks on Windows x64; on Linux callbacks and structures passed by value are missing.
- **Do not work**: `marshal`, `tkinter`, and packages made mostly of C such as `pandas` and `scipy`. If a library imports an
  unsupported module, the program is built with a warning and gets an `ImportError` only if it uses it.

The first build of a big package is slow (`requests`: about 3 minutes), then its modules come from a cache (6 seconds).
OpenSSL is linked into the executable on Windows: rebuild your programs to get its security updates.

## numpy

`import numpy` uses Viper's own version: a C++ engine linked into the executable, so nothing of Python or numpy has to be shipped.

- **Covered**: integer, float, bool, string and object arrays, indexing and broadcasting, ufuncs, reductions, statistics, sorting and sets, `linalg`, `random` (the same seed gives the same numbers), printing, `loadtxt`/`savetxt`, `.npy` files.
- **Missing**: complex arrays, dates, structured types, `fft`, `ma`, `polynomial`, `.npz`. Asking for them is an error, never a wrong result.
- **Different**: arrays are always stored in C order, `order="F"` is accepted and ignored; eigenvectors and singular vectors can have the opposite sign; packages that use numpy from C (`pandas`, `scipy`) do not work.

## Limits

- `exec` does not accept type parameters (`def f[T]`, `type X = ...`).
- Signal handlers get `None` instead of the stack frame.
- Library functions that nothing names are left out: reaching one dynamically raises `NotImplementedError`.
- Annotations are evaluated only if the program reads them (`get_type_hints`, `inspect.signature`, `__annotations__`...).
- Source code and the local variables of other functions are not available (`inspect.getsource`, `f_locals`). Tracebacks list every call, without the source lines.
- Reference cycles are freed as in CPython, except those that pass through the local variables of a suspended generator or coroutine.
- Text files default to UTF-8 on every system.

## Development

```bash
python tests/run_conformance.py [filter]   # compares the output of tests/cases with CPython
python tests/test_build.py                 # cache and single-file output
python tests/test_fetch.py                 # --fetch, without network
python tools/unicode_tables.py             # rebuilds the Unicode tables from the running Python
python test_suite.py                       # old static engine
```

`compiler.py` turns the AST into C++, `runtime/` holds the C++ runtime, `pylib/` the rewritten modules, `build.py`
runs the compiler (`VIPER_JOBS`: parallel jobs, `VIPER_CACHE`: cache folder, `VIPER_CACHE_MB`: its size, 2000 by default, `VIPER_CXXFLAGS`: extra compiler options). `core.py` is the original typed engine,
still available with `--static` ([reference](docs/static-engine.md)).

## License

**AGPL v3**. If you use Viper in a network service or distribute it, you must release your source code.  
Commercial licenses for proprietary use available upon request — contact **mauronofrio** (GitHub).
