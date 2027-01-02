# Viper 🐍➡️⚡

Viper compiles ordinary Python programs, **and the modules they import**, to a single native executable through
C++20. No annotations, no Python on the target machine. The priority is getting the same result as CPython;
speed comes second.

```bash
python viper.py app.py              # builds app.exe (app on Linux)
python viper.py app.py --run a b    # builds and runs with arguments "a b"
python viper.py app.py -o out.cpp   # writes one self-contained C++ file instead
python viper.py app.py -I libdir    # extra folder to search for modules
python viper.py app.py --licenses notices.txt   # also collects the license notices of what the program contains
python viper.py app.py --fetch      # downloads imported packages that are not installed
python viper.py app.py --train "a b"   # builds, runs it with arguments "a b", builds it again for what that run did most
```

**Requirements**: Python 3.10+ and g++ with C++20; development files of OpenSSL, zlib, bzip2 and xz for programs that use them.
Developed with g++ 15 (MSYS2) and Python 3.13 on Windows. Every change is also tested on GitHub with
g++ 16 on Windows Server and g++ 14 on Ubuntu 24.04. On Linux install the development files of OpenSSL, zlib, bzip2 and lzma
(`libssl-dev zlib1g-dev libbz2-dev liblzma-dev`) for the modules that need them. macOS is untested.

The first build takes a few minutes more: Viper's runtime is compiled twice, the second time for what a sample program has shown to run most.
It happens once for each compiler and version of Viper, and makes programs up to a fifth faster; `VIPER_TRAINED=0` does without. `--train` does the same for the whole program, with your own arguments.

## Comparison

Seconds, lower is better. The Python source is the same for the first three columns; the others are hand-written.

| Program | CPython 3.13 | **Viper** | Nuitka 4.4 | Node.js 24 | Go 1.25 | C++ `-O2` |
|---|---:|---:|---:|---:|---:|---:|
| `fib`: recursive calls | 0.85 | **0.18** | 0.91 | 0.09 | 0.04 | 0.01 |
| `loops`: integer arithmetic | 1.56 | **0.09** | 1.41 | 0.47 | 0.07 | 0.07 |
| `nbody`: objects and floats | 0.57 | **0.18** | 0.89 | 0.04 | 0.02 | 0.01 |
| `words`: strings and dicts | 0.34 | **0.15** | 0.35 | 0.21 | 0.07 | 0.10 |

Ryzen 9 7950X, Windows 11, best of 10 runs, start-up included; the Nuitka column comes from an earlier run on the same machine. Repeat with `python benchmarks/run.py`.
Numeric code gains the most; code made of objects, strings and dicts runs 1.5 to 3 times as fast as in CPython.
Some of what CPython has in C is slower here: arithmetic with `Decimal` and `datetime` and `list.pop(0)` take about twice as long, `re.sub` with a function 1.4 times. `json` and `urllib.parse` are 2 to 5 times as fast; sets and `asyncio` tasks a little faster. Objects take 1.2 to 1.6 times the memory; those with `__slots__` take as much as the others.

### Flask and Django

Requests per second, higher is better.

**Trained** is the same program, built with `--train`: Viper builds it, runs it once with the arguments you give, and builds it again for what that run did most, so that the C++ compiler makes the busiest code faster. It answers the same; here it is 5 to 16 percent faster and a fifth bigger. It takes longer to build, needs `g++`, and helps only if the run resembles real use: `python viper.py app.py --train "a b"`.

| | Flask, CPython | **Viper** | **trained** | Django, CPython | **Viper** | **trained** |
|---|---:|---:|---:|---:|---:|---:|
| HTML page with 50 rows, no network | 4440 | **8638** | **10013** | 1102 | **2461** | **2726** |
| JSON with 20 rows, no network | 10050 | **13622** | **15805** | 4787 | **6034** | **6492** |
| HTML page, waitress | 3464 | **5200** | **5559** | 832 | **1655** | **1764** |
| JSON, waitress | 6215 | **6612** | **6925** | 2171 | **2896** | **3032** |
| Start, first two answers, exit | 0.19 s | **0.05 s** | **0.05 s** | 0.33 s | **0.08 s** | **0.08 s** |
| Memory after 12000 requests | 28 MB | **33 MB** | **33 MB** | 44 MB | **47 MB** | **47 MB** |
| Size of the executable | | 48 MB | 58 MB | | 73 MB | 87 MB |

Pages made with templates are 1.5 to 2.5 times as fast. Short JSON answers, where nearly all the time goes into the framework, gain 25 to 55 percent, and with Flask behind a server 5 to 10.
Django reads its rows from SQLite; the server, [waitress](https://pypi.org/project/waitress/), has 8 threads and 8 clients. Both were built in an environment with only them and what they need: Django also takes in Pillow and other packages it finds.
Jinja templates known while building (files in `templates/`, texts in the program) become C++; those made while the program runs are interpreted, several times slower. Repeat with `python benchmarks/web.py`.

| | Viper | Nuitka | PyInstaller | Go, C++ |
|---|---|---|---|---|
| Input | Python | Python | Python | rewrite by hand |
| Result | one native file | native code + Python runtime | bundled interpreter | one native file |
| Python compatibility | [large subset](#limits) | nearly full | full | none |
| C extensions | [`numpy`](#numpy) and [some others](#modules), rewritten or compiled from their C sources | yes | yes | no |

If you need full compatibility or C extensions that are not among them, use Nuitka or PyInstaller.

## Modules

Imports are looked up next to your program and in `-I` folders, then in `pylib/` (Viper's versions of modules that
CPython writes in C), then among the installed packages and the standard library.

With `--fetch`, packages that are missing come from PyPI through pip, with what they need. Nothing is installed in your Python.

- `requirements.txt` next to the program decides the versions, also of what the packages need. If it has hashes they are checked, and every package must have one. Lines that cannot be used are reported.
- Downloads are kept, checked again at every build, and looked up again after a day unless hashes fix them.
- Only wheels are accepted, so no downloaded code runs on your machine while building. (An installed Jinja does run, to compile the templates of your program.) Still, check the spelling of what you import: a misspelled name may belong to a stranger's package.

- **Packages tried** with small programs, comparing the output with CPython (about 380):
  - web and network: `flask`, `django`, `fastapi`, `requests`, `httpx`, `aiohttp`, `urllib3`, `tornado`, `starlette`, `uvicorn`, `bottle`, `websockets`, `h11`, `dnspython`,
    `anyio`, `asgiref`, `graphql-core`, `feedparser`, `oauthlib`, `PyJWT`, `passlib`, `itsdangerous`, `WTForms`, `botocore`, `boto3`, `netaddr`,
    `djangorestframework`, `drf-spectacular`, `django-ninja`, `django-filter`, `django-cors-headers`, `django-environ`, `whitenoise`, `strawberry-graphql`, `Flask-SQLAlchemy`, `Flask-Login`, `Flask-WTF`, `flask-restx`, `Flask-Caching`, `Flask-Limiter`, `Flask-Babel`, `Flask-JWT-Extended`, `quart`, `falcon`, `sanic`, `litestar`, `pyramid`, `stripe`, `slack_sdk`, `docker`, `sentry-sdk`, `aiogram`, `discord.py`, `waitress`, `twilio`, `sendgrid`, `python-telegram-bot`, `bleach`, `html5lib`,
    `openai`, `anthropic`, `langchain-core`, `mcp`, `google-genai`, `mistralai`, `groq`, `cohere`, `ollama`, `huggingface_hub`, `PyGithub`, `python-gitlab`, `jira`, `google-api-python-client`, `azure-storage-blob`, `azure-identity`, `google-cloud-storage`, `slack_bolt`, `notion-client`, `dropbox`, `twisted`, `praw`, `tweepy`, `selenium`, `hvac`, `httplib2`, `nats-py`, `ldap3`, `paramiko`, `asyncssh`, `Authlib`, `python-jose`, `jwcrypto`, `joserfc`, `josepy`, `msal`, `google-auth`, `service-identity`,
    `flask-cors`, `flask-restful`, `flask-admin`, `flask-mail`, `flask-smorest`, `flasgger`, `djangorestframework-simplejwt`, `django-crispy-forms`, `django-import-export`, `flask-socketio`, `channels`, `graphene`, `ariadne`, `gql`, `aio-pika`, `imapclient`, `requests-oauthlib`, `gspread`, `pymodbus`,
    `caldav`, `niquests` (as `caldav` uses it), `websocket-client`, `simple-websocket`, `python-socketio`, `aiosmtpd`, `aiosmtplib`, `slowapi`, `sse-starlette`, `responses`, `respx`, `httpx-sse`, `asgi-lifespan`, `requests-mock`, `requests-toolbelt`, `python-multipart`, `backoff`, `h2`, `wsproto`, `zeep`, `GitPython` (it runs `git`), `dulwich`;
  - data and storage: `SQLAlchemy` (also its `asyncio` half), `alembic`, `sqlmodel`, `peewee`, `PyMySQL`, `mysql-connector-python` (its Python half), `neo4j`, `influxdb-client`, `redis`, `kafka-python`, `kombu`, `pika`, `paho-mqtt`, `sqlparse`, `openpyxl`, `XlsxWriter`, `xlrd`, `xlwt`, `fpdf2`, `pypdf`, `pdfminer.six`,
    `pydantic` 1 and 2, `pydantic-settings`, `cattrs`, `dacite`, `mashumaro`, `marshmallow-dataclass`, `tablib`, `dataclasses-json`, `marshmallow-sqlalchemy`, `marshmallow`, `cerberus`, `voluptuous`, `attrs`, `PyYAML`, `tomlkit`, `simplejson`, `jmespath`, `jsonpatch`, `pyasn1`, `asn1crypto`, `narwhals`,
    `elasticsearch`, `pymongo`, `mongoengine`, `tinydb`, `pony`, `aiosqlite`, `aiofiles`, `jsonschema`, `orjson`, `msgpack`, `msgspec`, `protobuf`, `ruamel.yaml`, `xmltodict`, `configobj`, `omegaconf`, `dynaconf`, `environs`, `deepdiff`, `glom`,
    `tortoise-orm`, `sqlglot`, `jsonpickle`, `jsonpath-ng`, `ics`, `vobject`, `pyzipper`, `filetype`, `pycountry`,
    `fastavro` (its Python half), `fsspec`, `joblib` (threads), `diskcache`, `aiocache`, `fakeredis`, `xmlschema`, `rdflib`, `apispec`, `openapi-spec-validator`, `nbformat`, `jsonlines`, `pyrsistent`, `addict`, `python-box`, `munch`, `dictdiffer`, `jsondiff`, `deepmerge`, `pdfplumber`;
  - text and languages: `jinja2`, `mako`, `chevron`, `pystache`, `beautifulsoup4`, `docutils`, `Pygments`, `Markdown`, `pymdown-extensions`, `markdown-it-py`, `babel`, `polib`,
    `lark`, `ply`, `pyparsing`, `pycparser`, `parso`, `pyflakes`, `pycodestyle`, `isort`, `natsort`, `Unidecode`, `emoji`, `python-slugify`, `inflection`,
    `tiktoken`, `tokenizers`, `rapidfuzz`, `jellyfish`, `textdistance`, `pathspec`, `mistune`, `tinycss2`, `cssselect`, `ftfy`, `astroid`, `black`, `phonenumbers`, `validators`, `email-validator`,
    `markdownify`, `html2text`, `readability-lxml`, `trafilatura`, `markdown2`, `commonmark`, `docstring-parser`, `parse`, `parsimonious`, `langdetect`, `dateparser`, `bibtexparser`, `yattag`, `dominate`, `autopep8`, `yapf`, `Sphinx` (extensions named in the program, not in a `conf.py` read later),
    `inflect`, `num2words`, `roman`, `pypinyin`, `textblob`, `vaderSentiment`, `chardet`, `gTTS` (its preparation of the text), `deep-translator`;
  - terminal: `rich`, `textual`, `typer`, `click`, `fire`, `prompt_toolkit`, `tqdm`, `colorama`, `colorlog`, `loguru`, `structlog`, `prettytable`, `tabulate`, `humanize`, `pyfiglet`, `qrcode`, `segno`, `termcolor`, `wcwidth`, `invoke`, `plumbum`, `cmd2`, `questionary`, `coloredlogs`;
  - mathematics and tools: `sympy`, `mpmath`, `networkx`, `simpy`, `more-itertools`, `faker` (in English and in the languages that the program names), `polyfactory`, `limits`, `sortedcontainers`, `toolz`, `boltons`, `pydash`, `returns`, `injector`, `transitions`, `wrapt`, `zope.interface`, `blinker`, `anytree`, `pluggy`, `tenacity`,
    `prometheus-client`, `opentelemetry-sdk`, `pendulum`, `cachetools`, `schedule`, `python-dateutil`, `isodate`, `arrow`, `pytz`, `croniter`, `python-crontab`, `APScheduler`, `celery`, `huey`, `dramatiq`, `pint`, `uncertainties`, `plotly` (the figures, not their pictures), `mido`, `pynmea2`, `distro`, `ecdsa`, `typeguard`,
    `icalendar`, `reportlab`, `qrcode`, `python-barcode`, `nltk` (stemmers, tokenizers, grammars), `geopy`, `holidays` (the countries that the program names), `astral`, `mutagen`, `scapy` (building and reading packets), `cookiecutter`, `watchdog`, `watchfiles`, `pyserial`, `pyotp`, `packaging`, `python-dotenv`, `rsa`, `m3u8`, `toml`, `pytest` (`raises`, `approx` and the like, not its runner),
    `freezegun`, `mimesis`, `funcy`, `pyhumps`, `docopt`, `pyee`, `icecream`, `shortuuid`, `hashids`, `python-ulid`, `python-json-logger`, `graphviz` and `pydot` (the text, not the pictures), `svgwrite`.
- **`cryptography`** 51 or later: Viper has its own version of the half written in Rust, over the same OpenSSL. All of the package is there: hashes, ciphers, Fernet, key derivation, every kind of key and format,
  certificates and their verification, OCSP, PKCS #7 and #12, HPKE. Its official tests give the same results as with CPython, except the few that call the C functions of OpenSSL directly or read source code.
  What the OpenSSL of a Linux system is too old for is reported as unsupported. `bcrypt` 4 or later has its native version too.
- **`Pillow`** 12 or later (tried 12.0, 13.0 and 13.1): its own C code is compiled into the program, against a version of Python's C API that Viper has for this (no Python inside). `--fetch` downloads those sources from PyPI, once.
  Image formats need their C libraries where you build: PNG always works, the others are left out if the library is missing (`PIL.features` tells). For all of them, on Windows
  `pacman -S mingw-w64-x86_64-{libjpeg-turbo,libtiff,openjpeg2,libwebp,libavif,lcms2,freetype,harfbuzz}`; on Ubuntu `apt install libjpeg-dev libtiff-dev libopenjp2-7-dev libwebp-dev libavif-dev liblcms2-dev libfreetype-dev libharfbuzz-dev libxcb1-dev`.
  In the 147 modules of its official tests run with both, one result is worse than with CPython: big-endian 16-bit images do not become numpy arrays. Not run: windows, clipboard, Qt, Tk, memory leaks.
- **`regex`** 2025 or later, and so `nltk`: compiled from its C sources in the same way, also with `--fetch`. All its official tests pass, but the one that starts the Python interpreter.
- **`lxml`** 6: its modules written in Cython, compiled in the same way with `--fetch`, on libxml2 and libxslt, which have to be there where you build (`pacman -S mingw-w64-x86_64-libxslt`; `apt install libxml2-dev libxslt1-dev`). With it `python-docx`, `python-pptx`, `docxtpl`, `parsel` and `premailer` work too.
  Of its 1913 official tests that were run, one is different: it asks where the package's C headers are. Not run: examples in the documentation and tests that use the network.
- **`pyOpenSSL`** 26, with `cryptography` 51: Viper calls the functions of OpenSSL in place of `cffi`, and so `twisted` has TLS. On Linux what needs callbacks (verification, SNI, ALPN, passwords asked) raises `NotImplementedError`.
- **`scrapy`** 2.20, with `--fetch` (it needs `lxml`, `brotli` and `backports.zstd`), over http and https. Viper has its own version of the half of `frostwork` written in Rust, except two things that raise `NotImplementedError`:
  guessing the encoding of a page that is not UTF-8 and does not say it (or says one that does not exist), and its selectors, that scrapy does not use. Scrapy does not warn of generators that return a value: there is no source to read.
- **`psutil`** 7, **`zstandard`**, **`backports.zstd`**, **`lz4`**, **`brotli`**, **`xxhash`**, **`mmh3`**, **`ujson`**, **`hiredis`**, **`httptools`** (`uvicorn` uses it when it is there), **`bitarray`** and **`pycryptodome`** (or `pycryptodomex`): their C sources too, with `--fetch`.
- **`pydantic`** 2.14 and so **`FastAPI`**: Viper has its own version of `pydantic_core` 2.50, the half written in Rust. Of its 5813 official tests that apply, 5788 give the same result as the original; most of the others look
  at reference counts or at the `repr()` of its inner objects. Another version of pydantic asks for another `pydantic_core`: the build says so.
- **`msgspec`** 0.23: its compiled half is a version of Viper's own that passes the package's tests, except those that look at the garbage collector or at the wording of a wrong call. It is slower than the original (about 20 times on typed data), which is C written for speed.
- **`orjson`** 3, **`rpds-py`** (for `jsonschema`) and **`greenlet`** 3 (for `SQLAlchemy` with `asyncio`) have native versions as well. orjson does not write numpy dates, which Viper's numpy does not have; the frames of a suspended greenlet cannot be seen.
- **`tiktoken`** (tried 0.14) has its own version of the half written in Rust: same tokens as the original with every vocabulary of OpenAI, 3 to 5 times as fast. Its patterns know Unicode groups and `\p{Han}`; a pattern with other scripts is reported.
- **`tokenizers`** 0.23 (the version that `transformers` 5 asks for; 1.0 is another library, and the build says so) has its own version of the half written in Rust: it loads a `tokenizer.json`, or a tokenizer made in the program, and gives the same ids,
  tokens, offsets and masks as the original, with every model, normalizer, pre-tokenizer, post-processor and decoder. It does not train, and a few rare constructs of regular expressions are missing (`\X`, `\K`, `\G`, references to groups, letters with accents after `(?i)`): a clear error tells.
  `Tokenizer.from_pretrained` works if `huggingface_hub` is installed where you build.
- **`watchfiles`** 1 has its own version of the half written in Rust, on the same functions of Windows and Linux.
- **`pywin32`**: `pywintypes`, `win32job` and the part of `win32api` about processes, handles and names; the constants of `win32con` and the like. A program that asks for more is told so.
- `msgpack`, `protobuf` and `rapidfuzz` run with their versions in Python, which they bring along: right, but slower than the compiled ones.
- **Flask and Django**: templates, static files and translations are put inside the executable, so one file is enough. Tried with a Django project that uses
  the ORM on SQLite, migrations, forms, sessions, the admin and `runserver`: same output as CPython. See their [speed](#flask-and-django).
- **Standard library**: most of it, often CPython's own Python files translated (`typing`, `enum`, `dataclasses`, `decimal`, `asyncio`, `email`,
  `xml`, `logging`, `argparse`...) on top of native parts written for Viper (`socket`, `ssl`, `zlib`, `bz2`, `lzma`, `hashlib`, `mmap`, `winreg`, `fcntl`, `termios`...).
- `eval`, `exec`, `compile` and `ast` work: programs that use them get a Python parser and interpreter, also translated to C++ (about 4 MB more).
  A Python file next to the program, such as a plugin, can be loaded with `importlib.util.spec_from_file_location`; what it imports must be in the program.
- `sqlite3` works through the SQLite library already in Windows 10 and later (`libsqlite3` on Linux).
- `threading`, `queue`, `concurrent.futures` with threads: one thread at a time runs Python code, as in CPython, so threads
  help programs that wait, not those that compute.
- `multiprocessing` and `ProcessPoolExecutor` use all the cores: the executable starts copies of itself. Write `if __name__ == "__main__":` as with CPython on Windows.
- `asyncio`: tasks, streams, servers, UDP, child processes. On Windows every loop uses `select()`; named pipes are missing.
- `subprocess` and `os.popen` work on Windows and Linux.
- `ctypes`: types, structures, calls and callbacks on Windows x64; on Linux callbacks and structures passed by value are missing.
- **Do not work**: `tkinter`, and packages made mostly of C such as `pandas`, `scipy` and `PyNaCl`; `trio` on Windows, which is made on `cffi`; recent `hypothesis`, half in Rust. If a library imports an
  unsupported module, the program is built with a warning and gets an `ImportError` only if it uses it.

The first build of a big package is slow (`requests`: about 3 minutes), then its modules come from a cache (6 seconds).
OpenSSL is linked into the executable on Windows: rebuild your programs to get its security updates.

## numpy

`import numpy` uses Viper's own version: a C++ engine linked into the executable, so nothing of Python or numpy has to be shipped.

- **Covered**: integer, float, bool, string and object arrays, indexing and broadcasting, ufuncs, reductions, statistics, sorting and sets, `linalg`, `random` (the same seed gives the same numbers), printing, `loadtxt`/`savetxt`, `.npy` files.
- **Missing**: complex arrays, dates, structured types, `fft`, `ma`, `polynomial`, `.npz`. Asking for them is an error, never a wrong result.
- **Different**: arrays are always stored in C order, `order="F"` is accepted and ignored; eigenvectors and singular vectors can have the opposite sign; packages that use numpy from C (`pandas`, `scipy`) do not work.

## What the executable contains

Your program and its modules as machine code, the C++ runtime, and the data files of packages and web projects (templates, static files, translations).

- **Files that look private stay out**: `.env`, keys and certificates, databases, backups, hidden files. The build lists what it puts in and what it leaves out: read it before you distribute the program.
- Text written in the program can be read in the executable, passwords included. Docstrings are there only if the program or a package may read them; the path of your folders is not.
- **Works of others** (Python's standard library, imported packages, OpenSSL, zlib...) keep their licenses, which usually ask to show a notice: distribute the file that `--licenses` writes with your program, and check the terms of the packages you import.
- A data file next to the executable is used in place of the one inside.

## Limits

- All NaN are the same object: `float("nan") in [float("nan")]` is `True`, and a set keeps only one of them. In CPython each has its own identity.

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
python tests/test_build.py                 # cache, contents of the executable, single-file output
python tests/test_fetch.py                 # --fetch, without network
python tools/unicode_tables.py             # rebuilds the Unicode tables from the running Python
python test_suite.py                       # old static engine
```

`compiler.py` turns the AST into C++, `runtime/` holds the C++ runtime, `pylib/` the rewritten modules, `build.py`
runs the compiler (`VIPER_JOBS`: parallel jobs, `VIPER_CACHE`: cache folder, `VIPER_CACHE_MB`: its size, 2000 by default, `VIPER_CXXFLAGS`: extra compiler options, `VIPER_TRAINED=0`: no training of the runtime). `core.py` is the original typed engine,
still available with `--static` ([reference](docs/static-engine.md)).

## License

**AGPL v3**, with an [exception](LICENSE-EXCEPTION.md) for what you make with it: **programs compiled with Viper are yours**, under any terms, closed source included,
even though they contain Viper's runtime (the packages you import keep their own licenses). If you distribute Viper itself, modified or not, or offer it as a network service, you must release your source code.  
Commercial licenses for proprietary use available upon request — contact **mauronofrio** (GitHub).
