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

**Requirements**: Python 3.10+ and g++ with C++20; OpenSSL and zlib development files for programs that use them.
Developed with g++ 15 (MSYS2) and Python 3.13 on Windows. **Linux is untested.**

## Comparison

Seconds, lower is better. The Python source is the same for the first three columns; the others are hand-written.

| Program | CPython 3.13 | **Viper** | Nuitka 4.4 | Node.js 24 | Go 1.25 | C++ `-O2` |
|---|---:|---:|---:|---:|---:|---:|
| `fib`: recursive calls | 0.94 | **0.15** | 0.91 | 0.11 | 0.04 | 0.02 |
| `loops`: integer arithmetic | 1.69 | **0.10** | 1.41 | 0.51 | 0.08 | 0.08 |
| `nbody`: objects and floats | 0.64 | **0.21** | 0.89 | 0.05 | 0.02 | 0.01 |
| `words`: strings and dicts | 0.40 | **0.20** | 0.35 | 0.25 | 0.08 | 0.12 |

Ryzen 9 7950X, Windows 11, best of 10 runs, start-up included. Repeat with `python benchmarks/run.py`.
Numeric code gains the most; code made of objects, strings and dicts runs 1.5 to 3 times as fast as in CPython.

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

- **Packages tried**: `requests`, `urllib3`, `PyYAML`, `click`, `beautifulsoup4`, `python-dateutil`, `packaging`,
  `Markdown`, `tabulate`, `humanize`, `python-slugify`, `toml`, `inflection`, `more-itertools`, `sortedcontainers`.
- **Standard library**: `socket`, `ssl`, `http.client`, `zlib`, `json`,
  `re`, `datetime`, `decimal`, `pathlib`, `argparse`, `logging`, `csv`, `dataclasses`, `typing`, `enum`,
  `collections`, `itertools`, `functools`, `random`, `hashlib`, `xml.etree` and many more.
- `sqlite3` works through the SQLite library already in Windows 10 and later (`libsqlite3` on Linux); authorizers, tracing, blobs and window functions written in Python are missing.
- `threading`, `queue`, `concurrent.futures` with threads: one thread at a time runs Python code, as in CPython, so threads
  help programs that wait, not those that compute. `multiprocessing` does not work.
- `asyncio`: tasks, streams, servers, UDP, child processes. On Windows every loop uses `select()`; named pipes are missing.
- `subprocess` and `os.popen` work on Windows only, for now.
- **Do not work**: `ctypes` and whatever else needs a C extension missing from `pylib/`;
  `attrs` and `jinja2`, which write Python code at run time. If a library imports an unsupported module, the program is built with
  a warning and gets an `ImportError` only if it uses it.

The first build of a big package is slow (`requests`: about 3 minutes), then its modules come from a cache (6 seconds).
OpenSSL is linked into the executable on Windows: rebuild your programs to get its security updates.

## numpy

`import numpy` uses Viper's own version: a C++ engine linked into the executable, so nothing of Python or numpy has to be shipped.

- **Covered**: integer, float, bool, string and object arrays, indexing and broadcasting, ufuncs, reductions, statistics, sorting and sets, `linalg`, `random` (the same seed gives the same numbers), printing, `loadtxt`/`savetxt`, `.npy` files.
- **Missing**: complex arrays, dates, structured types, `fft`, `ma`, `polynomial`, `.npz`. Asking for them is an error, never a wrong result.
- **Different**: arrays are always stored in C order, `order="F"` is accepted and ignored; eigenvectors and singular vectors can have the opposite sign; packages that use numpy from C (`pandas`, `scipy`) do not work.

## Limits

- Rejected: `eval`, `exec`, `compile`.
- `pickle` handles built-in types only. Signal handlers written in Python are not supported.
- Library functions that nothing names are left out: reaching one dynamically raises `NotImplementedError`.
- Annotations are evaluated only if the program reads them (`get_type_hints`, `inspect.signature`, `__annotations__`...).
- `inspect` does not know source code or running stack frames. Tracebacks list every call, without the source lines.
- Reference cycles are never freed.
- Text files default to UTF-8 on every system.

## Development

```bash
python tests/run_conformance.py [filter]   # compares the output of tests/cases with CPython
python tests/test_build.py                 # cache and single-file output
python tests/test_fetch.py                 # --fetch, without network
python test_suite.py                       # old static engine
```

`compiler.py` turns the AST into C++, `runtime/` holds the C++ runtime, `pylib/` the rewritten modules, `build.py`
runs the compiler (`VIPER_JOBS`: parallel jobs, `VIPER_CACHE`: cache folder). `core.py` is the original typed engine,
still available with `--static` ([reference](docs/static-engine.md)).
