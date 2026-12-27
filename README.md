# Viper 🐍➡️⚡

**Viper** compiles Python programs to native executables through C++20.
You write ordinary Python, no annotations needed, and get a single executable that does not need Python installed.

The priority is **the same result as Python**: arbitrary-size integers, reference semantics, ordered dicts,
exceptions, generators, closures and metaclasses behave as in CPython. Speed comes second.

## Usage

```bash
python viper.py app.py              # builds app.exe (app on Linux) next to the source
python viper.py app.py --run a b    # builds and runs, passing "a b" to the program
python viper.py app.py -o out.exe   # chooses the output
python viper.py app.py -o out.cpp   # writes one self-contained C++20 file
python viper.py app.py -I libdir    # extra folder to search for modules
```

Requirements: Python 3.10+ and `g++` with C++20 coroutines. Developed and tested with g++ 15 (MSYS2) and
Python 3.13 on Windows; Linux code paths exist but have not been tested yet.

## Imported modules

Imports are translated too and end up in the executable. A module is searched in this order:

1. next to your program, and in `-I` folders;
2. `pylib/`: Viper's own versions of modules that CPython writes in C or that depend on interpreter internals;
3. the installed packages and the standard library, translated from their Python source.

Library functions that nothing in the program names are left out, to keep build times down. If one is reached
dynamically (`getattr` with a computed name) the program raises `NotImplementedError` with an explanation.

Import-tested: abc argparse base64 bisect calendar collections configparser contextlib copy csv dataclasses
datetime decimal difflib email enum fnmatch fractions functools glob hashlib heapq hmac html io itertools json
logging math numbers operator os pathlib pprint queue random re secrets shlex shutil statistics string struct
tempfile textwrap time traceback types typing urllib.parse uuid warnings weakref xml.etree.ElementTree.

**Not available yet**: anything built on a C extension without a replacement in `pylib/`, such as `socket`, `ssl`
(so also `requests` and `urllib3`), `subprocess`, `zlib`, `sqlite3`, `numpy`.

## Known limits

- `async`/`await`, `except*`, complex numbers, `eval`, `exec`, `globals()` and `locals()` are rejected.
- Threads do not start: `threading` offers its locks and events only, `Thread.start()` raises.
- `pickle` handles built-in types, not instances of your classes.
- Tracebacks show the line of the error, not the whole call stack.
- Reference cycles are not collected: they stay in memory until the program ends.

## Tests

```bash
python tests/run_conformance.py [filter]   # runs tests/cases/*.py with CPython and Viper and compares the output
python test_suite.py                       # static engine
```

## Layout

| Path | Content |
|------|---------|
| `compiler.py` | Python AST → C++ |
| `runtime/` | C++ runtime: objects, operators, builtins, native modules |
| `pylib/` | Standard modules rewritten for Viper |
| `build.py` | Finds the C++ compiler, caches the compiled runtime |
| `core.py` | The original static engine, `--static` ([reference](docs/static-engine.md)) |
