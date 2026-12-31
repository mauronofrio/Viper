"""Modules that packages have in C. Viper compiles the C sources of the package, as its author published them on PyPI,
against its own version of Python's C API (runtime/capi): the program contains neither Python nor its library."""
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

import build

WINDOWS = sys.platform == "win32"


class SourceError(Exception):
    pass


class CModule:
    """One module: its .c files, its options for the compiler, the headers of the libraries it uses and what to link."""
    def __init__(self, name, folder, sources, flags=(), headers=(), libs=(), needs=(), table=False):
        self.imports = sorted({n for f in sources for x in re.findall(rb'PyImport_ImportModule(?:NoBlock)?\(\s*"([\w.]+)"', f.read_bytes()) if (n := x.decode()).split(".")[0] in sys.stdlib_module_names})      # what it imports when it gets there
        self.table = table         # not a module of Python but a library: a module with the addresses of its functions is made
        self.name, self.folder, self.sources, self.flags, self.headers, self.libs, self.needs = name, folder, sources, list(flags), tuple(headers), list(libs), needs

    @property
    def init(self):
        return "PyInit_" + self.name.rpartition(".")[2]

    @property
    def start(self):
        """The name of that function in the program: two packages may have modules with the same last name."""
        return "PyInit_" + self.name.replace("_", "__").replace(".", "_")

    def words(self):
        """The strings of its sources that may be names of something in Python."""
        found, files, i = set(), list(self.sources), 0
        while i < len(files):
            text = files[i].read_bytes()
            found |= {x.decode() for x in re.findall(rb'"([A-Za-z_]\w*)"', text) + re.findall(rb"PyModule_Add\w+Macro\(\s*\w+\s*,\s*(\w+)", text)}
            files += [p for x in re.findall(rb'^#\s*include\s+"([^"]+\.c)"', text, re.M) if (p := files[i].parent / x.decode()).is_file() and p not in files]
            i += 1
        return found


def first(*names):
    """The first of these headers that is installed."""
    return next((n for n in names if include_dir(n)), None)


@functools.lru_cache(None)
def include_dirs():
    """Where the compiler looks for headers."""
    text = subprocess.run([build.find_compiler(), "-x", "c", "-E", "-v", os.devnull], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return [Path(x.strip()) for x in re.search(r"<\.\.\.>.*?\n(.*?)\n\S", text, re.S)[1].splitlines()] if "<...>" in text else []


def include_dir(header):
    """The folder where a header is; some libraries keep theirs in one of their own. None if it is not installed."""
    return next(((d / header).parent for d in include_dirs() if (d / header).is_file()), None)


# What a static library of MSYS2 asks for in turn. On Linux the shared ones know it themselves.
TIFF = ["-lwebp", "-lsharpyuv", "-lzstd", "-llzma", "-lLerc", "-ljpeg", "-ldeflate", "-lz"]
HARFBUZZ = ["-lharfbuzz", "-lfreetype", "-lpng", "-lz", "-lbz2", "-lbrotlidec", "-lbrotlicommon", "-lgraphite2", "-lgdi32", "-lrpcrt4", "-luser32", "-lws2_32", "-lole32", "-lwinmm", "-lshlwapi", "-luuid", "-lntdll"]
AVIF = ["-lyuv", "-lsharpyuv", "-ldav1d", "-lrav1e", "-lSvtAv1Enc", "-laom", "-lws2_32", "-luserenv", "-lntdll", "-lbcrypt"]


def pillow(folder, version):
    src = folder / "src"
    names = {t: re.findall(r'"(\w+)"', m[1]) for t in ("_IMAGING", "_LIB_IMAGING") if (m := re.search(rf"^{t} = \((.*?)\)", (folder / "setup.py").read_text(encoding="utf-8"), re.M | re.S))}
    if len(names) != 2:
        raise SourceError(f"the sources of pillow {version} are not laid out as Viper expects")
    flags, headers, libs = [f'-DPILLOW_VERSION="{version}"'], [], []

    def use(header, define, *lib):
        if header:
            flags.append(f"-D{define}")
            headers.append(header)
            libs.extend(lib)
        return header
    if use(first("tiffio.h"), "HAVE_LIBTIFF", "-ltiff", *(TIFF if WINDOWS else ())) and WINDOWS:
        flags.append("-DUSE_WIN32_FILEIO")
    use(first("jpeglib.h"), "HAVE_LIBJPEG", "-ljpeg")
    if jp2 := use(first(*(f"openjpeg-2.{n}/openjpeg.h" for n in range(9, 2, -1))), "HAVE_OPENJPEG", "-lopenjp2"):
        flags += [*(["-DOPJ_STATIC"] if WINDOWS else []), ("-include-dir", jp2)]           # elsewhere it hides the functions of the shared library
    use(first("zlib.h"), "HAVE_LIBZ", "-lz")
    if WINDOWS:
        libs += ["-lgdi32", "-luser32", "-lole32"]
    else:
        use(first("xcb/xcb.h"), "HAVE_XCB", "-lxcb")
    made = {"_imaging": CModule("PIL._imaging", folder, [src / "_imaging.c", *(src / f"{n}.c" for n in names["_IMAGING"]), *(src / "libImaging" / f"{n}.c" for n in dict.fromkeys(["Mode", *names["_LIB_IMAGING"]]) if (src / "libImaging" / f"{n}.c").is_file())], flags, headers, libs)}
    mode = [m for m in [src / "libImaging" / "Mode.c"] if m.is_file()]
    for n in ("_imagingmath", "_imagingmorph"):
        made[n] = CModule(f"PIL.{n}", folder, [src / f"{n}.c", *mode])
    if h := first("freetype2/ft2build.h"):
        more = [("-include-dir", h)]
        extra = []
        if hb := first("harfbuzz/hb.h"):
            more += [("-include-dir", hb), "-DHAVE_RAQM", "-I" + str(src / "thirdparty" / "raqm"), "-I" + str(src / "thirdparty" / "fribidi-shim")]
            extra = [src / "thirdparty" / "raqm" / "raqm.c", src / "thirdparty" / "fribidi-shim" / "fribidi.c"]
        made["_imagingft"] = CModule("PIL._imagingft", folder, [src / "_imagingft.c", *extra, *mode], more, [h] + [hb] * bool(hb), HARFBUZZ if WINDOWS else ["-lharfbuzz"] * bool(hb) + ["-lfreetype", "-ldl"])
    if first("lcms2.h"):
        made["_imagingcms"] = CModule("PIL._imagingcms", folder, [src / "_imagingcms.c", *mode], (), ["lcms2.h"], ["-llcms2", *(["-lgdi32", "-luser32"] if WINDOWS else [])], ("datetime",))
    if first("webp/encode.h") and first("webp/mux.h"):
        made["_webp"] = CModule("PIL._webp", folder, [src / "_webp.c", *mode], (), ["webp/encode.h", "webp/mux.h"], ["-lwebpmux", "-lwebpdemux", "-lwebp", *(["-lsharpyuv"] if WINDOWS else [])])
    if first("avif/avif.h"):
        made["_avif"] = CModule("PIL._avif", folder, [src / "_avif.c", *mode], (), ["avif/avif.h"], ["-lavif", *(AVIF if WINDOWS else [])])
    return {m.name: m for m in made.values()}


def regex(folder, version):
    src = next((d for d in (folder / "src", folder / "regex_3") if (d / "_regex.c").is_file()), None)
    if src is None:
        raise SourceError(f"the sources of regex {version} are not laid out as Viper expects")
    return {"regex._regex": CModule("regex._regex", folder, [src / "_regex.c", src / "_regex_unicode.c"])}


def sources(folder, *patterns):
    """The files of a package that its setup.py names; an error if they are not there: this version is laid out in another way."""
    found = []
    for p in patterns:
        files = sorted(folder.glob(p))
        if not files:
            raise SourceError(f"the sources of {folder.name} are not laid out as Viper expects: no {p}")
        found += files
    return found


def psutil(folder, version):
    name = "psutil._psutil_windows" if WINDOWS else "psutil._psutil_linux"
    flags = ["-fcommon", "-DPSUTIL_SIZEOF_PID_T=4", "-DPSUTIL_VERSION=" + version.replace(".", "")]
    if WINDOWS:
        system = ["-DPSUTIL_WINDOWS=1", "-D_WIN32_WINNT=0x0A00", "-D_AVAIL_WINVER_=0x0A00", "-D_CRT_SECURE_NO_WARNINGS", "-DPSAPI_VERSION=1", "-include", "psutil_mingw.h"]
        libs = ["-ladvapi32", "-lkernel32", "-lnetapi32", "-lpdh", "-lpowrprof", "-lpsapi", "-lshell32", "-lws2_32", "-liphlpapi", "-lwtsapi32", "-lntdll"]
        files = sources(folder, "psutil/arch/all/*.c", "psutil/_psutil_windows.c", "psutil/arch/windows/*.c")
    else:
        system, libs = ["-DPSUTIL_POSIX=1", "-DPSUTIL_LINUX=1"], []
        files = sources(folder, "psutil/arch/all/*.c", "psutil/arch/posix/*.c", "psutil/_psutil_linux.c", "psutil/arch/linux/*.c")
    return {name: CModule(name, folder, files, flags + system, (), libs)}


def lz4(folder, version):
    more = {"_version": (), "block._block": ("lz4hc",), "frame._frame": ("lz4hc", "lz4frame", "xxhash"), "stream._stream": ("lz4hc",)}
    return {(name := f"lz4.{n}"): CModule(name, folder, sources(folder, f"lz4/{n.replace('.', '/')}.c", *(f"lz4libs/{x}.c" for x in ("lz4", *lib))), ["-I" + str(folder / "lz4libs")]) for n, lib in more.items() if n != "stream._stream" or (folder / "lz4" / "stream").is_dir()}


def xxhash(folder, version):
    return {"xxhash._xxhash": CModule("xxhash._xxhash", folder, sources(folder, "src/_xxhash.c", "deps/xxhash/xxhash.c"), ["-I" + str(folder / "deps" / "xxhash")])}


def mmh3(folder, version):
    return {"mmh3": CModule("mmh3", folder, sources(folder, "src/mmh3/mmh3module.c", "src/mmh3/murmurhash3.c"))}


def ujson(folder, version):
    conversion = "src/ujson/deps/double-conversion/double-conversion"
    return {"ujson": CModule("ujson", folder, sources(folder, conversion + "/*.cc", "src/ujson/dconv_wrapper.cc", "src/ujson/ujson.c", "src/ujson/encode.c", "src/ujson/decode.c"),
                             ["-I" + str(folder / "src" / "ujson"), "-I" + str(folder / conversion), "-D_GNU_SOURCE", f'-DUJSON_VERSION="{version}"'])}


def zstandard(folder, version):
    flags = ["-I" + str(folder / "c-ext"), "-I" + str(folder / "zstd"), "-DZSTD_SINGLE_FILE", "-DZSTDLIB_VISIBLE=", "-DZDICTLIB_VISIBLE=", "-DZSTDERRORLIB_VISIBLE="]
    return {"zstandard.backend_c": CModule("zstandard.backend_c", folder, sources(folder, "c-ext/backend_c.c"), flags)}


def brotli(folder, version):
    return {"_brotli": CModule("_brotli", folder, sources(folder, "python/_brotli.c", "c/common/*.c", "c/dec/*.c", "c/enc/*.c"), ["-I" + str(folder / "c" / "include")] + ([] if WINDOWS else ["-DOS_LINUX"]))}


def hiredis(folder, version):
    files = sources(folder, "src/*.c", *(f"vendor/hiredis/{n}.c" for n in ("alloc", "async", "hiredis", "net", "read", "sds", "sockcompat")))
    return {"hiredis.hiredis": CModule("hiredis.hiredis", folder, files, ["-I" + str(folder / "vendor")], (), ["-lws2_32"] if WINDOWS else [])}


def bitarray(folder, version):
    return {n: CModule(n, folder, sources(folder, n.replace(".", "/") + ".c")) for n in ("bitarray._bitarray", "bitarray._util")}


def pycryptodome(folder, version):
    """Its C libraries know nothing of Python: pylib/_pycryptodome.py calls their functions."""
    flags = ["-I" + str(folder / "src"), "-I" + str(folder / "src" / "libtom"), "-DNO_CPYTHON_MODULE", "-Ddllexport=unused", "-DHAVE_STDINT_H", "-DSYS_BITS=64", "-DHAVE_UINT128", "-DHAVE_CPUID_H", "-DHAVE_X86INTRIN_H", "-DUSE_SSE2", *([] if WINDOWS else ["-DHAVE_POSIX_MEMALIGN"])]
    special = {"aesni": ["-maes"], "clmul": ["-mpclmul", "-mssse3", "-DHAVE_WMMINTRIN_H", "-DHAVE_TMMINTRIN_H"], "avx2_bmi2": ["-mavx2", "-mbmi", "-mbmi2"], "shani": ["-msha", "-msse4.1"], "bmi2_adx": ["-mbmi2", "-madx"]}
    found = {}
    for name, files in re.findall(r'Extension\(\s*"([\w.]+)".*?sources=\[(.*?)\]', (folder / "setup.py").read_text(encoding="utf-8"), re.S):
        if folder.name.startswith("pycryptodomex"):        # its setup.py renames them
            name = name.replace("Crypto.", "Cryptodome.", 1)
        if not name.endswith(("_armv8", "_pmull")):
            found[name] = CModule(name, folder, sources(folder, *[x[1] for x in re.findall(r"""(["'])(.*?)\1""", files)]), flags + [x for k, v in special.items() if name.endswith("_" + k) for x in v], table=True)
    return found


def httptools(folder, version):
    """Its two parsers are plain C; what the package writes in Cython around them is in runtime/capi."""
    if [int(x) for x in version.split(".")[:2]] < [0, 7]:
        return {}                # their llhttp is another
    http, url = folder / "vendor" / "llhttp", folder / "vendor" / "http-parser"
    return {"httptools.parser.parser": CModule("httptools.parser.parser", folder, [build.RUNTIME / "capi" / "httptools_parser.c", *sources(folder, "vendor/llhttp/src/*.c")], ["-I" + str(http / "include"), "-Ddllexport=unused"]),
            "httptools.parser.url_parser": CModule("httptools.parser.url_parser", folder, [build.RUNTIME / "capi" / "httptools_url.c", *sources(folder, "vendor/http-parser/http_parser.c")], ["-I" + str(url)])}


# Package -> its name on PyPI, the oldest version that is known to work and what tells its modules
PACKAGES = {"PIL": ("pillow", 12, pillow), "regex": ("regex", 2025, regex), "psutil": ("psutil", 7, psutil), "lz4": ("lz4", 4, lz4), "xxhash": ("xxhash", 3, xxhash), "mmh3": ("mmh3", 5, mmh3),
            "ujson": ("ujson", 5, ujson), "zstandard": ("zstandard", 0, zstandard), "_brotli": ("brotli", 1, brotli), "hiredis": ("hiredis", 3, hiredis), "bitarray": ("bitarray", 3, bitarray), "httptools": ("httptools", 0, httptools),
            "Crypto": ("pycryptodome", 3, pycryptodome), "Cryptodome": ("pycryptodomex", 3, pycryptodome)}


def folder_of(dist, version):
    base = os.environ.get("VIPER_SOURCES")
    return (Path(base) if base else build.cache_dir() / "sources") / f"{dist}-{version}"


def download(dist, version):
    """Puts the sources of a package, as published on PyPI, where the next builds find them."""
    target = folder_of(dist, version)
    if target.is_dir():
        return target
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{dist}/{version}/json", timeout=60) as r:
            found = [u for u in json.load(r)["urls"] if u["packagetype"] == "sdist" and u["filename"].endswith(".tar.gz")]
        if not found:
            raise SourceError(f"{dist} {version} has no sources on PyPI")
        with urllib.request.urlopen(found[0]["url"], timeout=60) as r:
            data = r.read()
    except (OSError, ValueError, KeyError) as e:
        raise SourceError(f"could not download the sources of {dist} {version}: {e}") from e
    if hashlib.sha256(data).hexdigest() != found[0]["digests"]["sha256"]:
        raise SourceError(f"the sources of {dist} {version} did not arrive intact")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=target.parent))
    try:
        archive = tmp / "sources.tar.gz"
        archive.write_bytes(data)
        with tarfile.open(archive) as t:
            t.extractall(tmp / "x", filter="data")
        top = [p for p in (tmp / "x").iterdir() if p.is_dir()]
        if len(top) != 1:
            raise SourceError(f"the sources of {dist} {version} are not laid out as usual")
        try:
            os.rename(top[0], target)
        except OSError:                     # another process was faster
            if not target.is_dir():
                raise
    except (OSError, tarfile.TarError) as e:
        raise SourceError(f"could not unpack the sources of {dist} {version}: {e}") from e
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"viper: downloaded the sources of {dist} {version}", file=sys.stderr)
    return target


def module_objects(cxx, module, each):
    """The object files of a module; `each` runs its compilations side by side. All their global names but the PyInit_ function get
    a prefix: modules that were libraries of their own have functions with the same names. (Joining the files and hiding the names
    would be shorter, but on Windows the linker then writes wrong places in the table that exceptions need.)"""
    flags = [x if isinstance(x, str) else "-I" + str(include_dir(x[1])) for x in module.flags]
    flags = ["-O2", "-w", *(["-mcmodel=small"] if WINDOWS else ["-D_GNU_SOURCE"]), *flags]      # the other model shares sections between object files, and hiding names breaks them
    ours = sorted((build.RUNTIME / "capi").glob("*.h"))
    known = b"".join(f.read_bytes() for f in sorted(module.folder.rglob("*.h")) + ours)
    known += b"".join((include_dir(h) / Path(h).name).read_bytes() for h in module.headers)
    # no path of this machine may stay in the program, nor change what is in the cache
    shown = f"{module.folder.name} {' '.join(flags)}".replace(str(module.folder), ".").encode()

    def make(source):
        return build.cached(cxx, f"c-{module.name}-{source.stem}", shown + known + source.read_bytes(), lambda out: [
            cxx, *(["-x", "c", "-std=gnu17"] if source.suffix == ".c" else ["-x", "c++", "-std=c++17", "-fno-threadsafe-statics"]), *flags, f"-ffile-prefix-map={module.folder}{os.sep}=", f"-fmacro-prefix-map={build.plain(build.RUNTIME)}{os.sep}=", "-I", build.RUNTIME / "capi", "-c", source, "-o", out])
    parts = list(each(make, module.sources))

    def tool(name):
        return shutil.which(name, path=os.pathsep.join([str(Path(cxx).parent), os.environ.get("PATH", "")])) or name

    listed = subprocess.run([tool("nm"), "-g", "--defined-only", "-P", *parts], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if listed.returncode:
        raise build.BuildError(f"cannot read the object files of {module.name}: {listed.stderr.strip()[-500:]}")
    if module.table:
        functions = sorted({x[0] for line in listed.stdout.splitlines() if len(x := line.split()) > 2 and x[1] == "T"})
        text = ("#include <Python.h>\n" + "".join(f"extern void {n}(void);\n" for n in functions) + "static const struct { const char* name; void (*at)(void); } all[] = {" + "".join(f'{{"{n}", {n}}}, ' for n in functions)
                + "{0, 0}};\nstatic struct PyModuleDef def = {PyModuleDef_HEAD_INIT, \"" + module.name + "\", 0, -1, 0};\nPyMODINIT_FUNC " + module.init
                + "(void) {\n    PyObject *m = PyModule_Create(&def), *d = PyDict_New(), *x; int i;\n    for (i = 0; all[i].name; ++i) { x = PyLong_FromVoidPtr((void*)all[i].at); PyDict_SetItemString(d, all[i].name, x); Py_DECREF(x); }\n"
                + "    PyModule_AddObject(m, \"_functions\", d); return m;\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "functions.c"
            source.write_text(text, encoding="utf-8", newline="\n")
            parts.append(build.cached(cxx, f"c-{module.name}-functions", known + text.encode(), lambda out: [cxx, "-x", "c", "-std=gnu17", "-O1", "-w", *(["-mcmodel=small"] if WINDOWS else []), f"-ffile-prefix-map={tmp}{os.sep}=", "-I", build.RUNTIME / "capi", "-c", source, "-o", out]))
    names = sorted({line.split()[0] for line in listed.stdout.splitlines() if len(line.split()) > 2 and not line.startswith("_Z")} - {module.init})         # C++ code has names of its own, some shared with the standard library
    prefix = module.init[len("PyInit_"):] + "_viper_" + hashlib.sha256(module.name.encode()).hexdigest()[:8] + "_"
    renames = "".join(f"{n} {prefix}{n}\n" for n in names) + f"{module.init} {module.start}\n" * (module.start != module.init)
    with tempfile.TemporaryDirectory() as tmp:
        table = Path(tmp) / "names.txt"
        table.write_text(renames, encoding="utf-8", newline="\n")
        return [build.cached(cxx, f"c-{module.name}-{p.stem.split('-')[-2]}", b"renamed" + p.name.encode() + renames.encode(), lambda out, p=p: [
            tool("objcopy"), "--redefine-syms", table, p, out]) for p in parts]
