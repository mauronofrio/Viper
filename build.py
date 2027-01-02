"""Compiles generated C++ into an executable, caching the prebuilt runtime."""
import concurrent.futures
import functools
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import tables

RUNTIME = Path(__file__).resolve().parent / "runtime"
FLAGS = ["-std=c++20", "-O2", "-w", "-fno-threadsafe-statics", *(["-Wa,-mbig-obj"] if sys.platform == "win32" else []), *os.environ.get("VIPER_CXXFLAGS", "").split()]


class BuildError(Exception):
    pass


def find_compiler():
    cands = [os.environ.get("CXX"), "g++", "clang++"]
    for c in cands:
        if c and shutil.which(c):
            return shutil.which(c)
    raise BuildError("no C++20 compiler found: install g++ >= 11 or clang++ >= 15, or set CXX")


# Native extension modules: source file, libraries. Linked only into programs that use them.
SSL_LIBS = ["-lssl", "-lcrypto"]
EXTENSIONS = {
    "_cjk": ("ext_cjk.cpp", [], []),
    "_ucd": ("ext_ucd.cpp", [], []),
    "_nd": ("ext_nd.cpp", [], []),
    "_sqlite": ("ext_sqlite.cpp", [], ["-ldl"]),
    "_accel": ("ext_accel.cpp", [], []),
    "_xml": ("ext_xml.cpp", [], []),
    "_hash": ("ext_hash.cpp", [], []),
    "_win": ("ext_win.cpp", [], []),
    "_ctypes_rt": ("ext_ctypes.cpp", [], ["-ldl"]),
    "_array": ("ext_array.cpp", [], []),
    "_csvrt": ("ext_csv.cpp", [], []),
    "_capi": ("ext_capi.cpp", [], []),
    "_bcryptrt": ("ext_bcrypt.cpp", [], []),
    "_rawcall": ("ext_rawcall.cpp", [], []),
    "_iter": ("ext_iter.cpp", [], []),
    "_membuf": ("ext_mem.cpp", [], []),
    "_picklert": ("ext_pickle.cpp", [], []),
    "_mmap": ("ext_mmap.cpp", [], []),
    "_dt": ("ext_dt.cpp", [], []),
    "_aio": ("ext_aio.cpp", [], []),
    "_dec": ("ext_dec.cpp", [], []),
    "_fiber": ("ext_fiber.cpp", [], []),
    "_orj": ("ext_orjson.cpp", [], []),
    "_tik": ("ext_tik.cpp", [], []),
    "_tok": ("ext_tok.cpp", [], []),
    "_watch": ("ext_watch.cpp", [], ["-pthread"]),
    "_lock": ("ext_thread.cpp", [], ["-pthread"]),
    "_unix": ("ext_unix.cpp", [], ["-lutil"]),
    "_mp": ("ext_mp.cpp", [], ["-pthread", "-lrt"]),
    "_proc": ("ext_proc.cpp", [], ["-pthread"]),
    "_net": ("ext_net.cpp", ["-lws2_32"], []),
    "_zlib": ("ext_zlib.cpp", ["-lz"], ["-lz"]),
    "_bz2rt": ("ext_bz2.cpp", ["-lbz2"], ["-lbz2"]),
    "_lzmart": ("ext_lzma.cpp", ["-llzma"], ["-llzma"]),
    "_crypt": ("ext_crypt.cpp", ["-lcrypto", "-lcrypt32", "-lws2_32", "-lgdi32", "-ladvapi32", "-luser32"], ["-lcrypto"]),
    "_ckeys": ("ext_ckeys.cpp", ["-lcrypto", "-lcrypt32", "-lws2_32", "-lgdi32", "-ladvapi32", "-luser32"], ["-lcrypto"]),
    "_ossl": ("ext_ossl.cpp", [*SSL_LIBS, "-lcrypt32", "-lws2_32", "-lgdi32", "-ladvapi32", "-luser32"], SSL_LIBS),
    "_tls": ("ext_tls.cpp", [*SSL_LIBS, "-lcrypt32", "-lws2_32", "-lgdi32", "-ladvapi32", "-luser32"], SSL_LIBS),
}


def used_extensions(code):
    return re.findall(r'^    add_native\("(\w+)"', code, re.M)


def jobs():
    return int(os.environ.get("VIPER_JOBS") or max(1, (os.cpu_count() or 2) * 3 // 4))


# --wrap: sizes the C++ library refuses become a MemoryError (see rt_lib.inc)
LINK = (["-static", "-Wl,--stack,536870912"] if sys.platform == "win32" else ["-pthread"]) + ["-Wl,--wrap=_ZSt20__throw_length_errorPKc"]


def ext_libs(names):
    return [x for n in names for x in EXTENSIONS[n][1 if sys.platform == "win32" else 2]]


def cache_dir():
    base = os.environ.get("VIPER_CACHE")
    if not base:
        root = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else os.environ.get("XDG_CACHE_HOME")
        base = Path(root) / "viper" if root else Path.home() / ".cache" / "viper"
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def plain(path):
    """The path in letters the compiler understands: on Windows it reads its arguments in the old code page. The file may not exist yet."""
    path = Path(path)
    if sys.platform != "win32" or str(path).isascii():
        return path
    import ctypes
    folder = path if path.is_dir() else path.parent
    text = ctypes.create_unicode_buffer(32768)
    if ctypes.windll.kernel32.GetShortPathNameW(str(folder.resolve()), text, len(text)) and text.value.isascii() and (folder == path or path.name.isascii()):
        return Path(text.value) if folder == path else Path(text.value) / path.name
    raise BuildError(f"the C++ compiler cannot read the path {path}: set VIPER_CACHE and TEMP to folders with names in plain ASCII letters")


class DamagedCache(BuildError):
    """Some object files of the cache were unreadable; they are gone now."""


def run(cmd):
    temp = str(plain(tempfile.gettempdir()))            # where the compiler puts its own files
    env = dict(os.environ, TMP=temp, TEMP=temp, TMPDIR=temp)
    r = subprocess.run([str(plain(c) if isinstance(c, Path) else c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if r.returncode:
        raise BuildError("C++ compiler failed (this is a Viper bug, please report it):\n" + r.stderr[:4000])


def table_dir():
    """Folder with the generated character tables."""
    h = hashlib.sha256(Path(tables.__file__).read_bytes() + sys.version.encode()).hexdigest()[:16]
    d = cache_dir() / f"tables-{h}"
    if not d.exists():
        tmp = Path(tempfile.mkdtemp(dir=cache_dir()))
        for name, make in tables.TABLES.items():
            (tmp / name).write_text(make(), encoding="utf-8")
        try:
            os.rename(tmp, d)
        except OSError:         # another process was faster
            shutil.rmtree(tmp, ignore_errors=True)
    return in_use(d)


@functools.lru_cache(None)
def compiler_id(cxx):
    return cxx.encode() + subprocess.run([cxx, "--version"], capture_output=True).stdout + table_dir().name.encode()


@functools.lru_cache(None)
def has_header(name):
    """Whether the development files of an optional C library are installed."""
    try:
        cxx = find_compiler()
    except BuildError:
        return False
    places = " ".join(os.environ.get(x, "") for x in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH"))
    known = cache_dir() / f"has-{re.sub(r'\W', '_', name)}-{hashlib.sha256(compiler_id(cxx) + places.encode()).hexdigest()[:20]}"
    if known.exists():
        return True
    found = subprocess.run([cxx, "-x", "c++", "-E", "-include", name, os.devnull], capture_output=True).returncode == 0
    if found:                   # it may be installed later: only the good news is kept
        known.touch()
    return found


def cached(cxx, name, content, command):
    """Path of the object file for `content`, running `command(output)` if it is not in the cache."""
    obj = cache_dir() / f"{name}-{hashlib.sha256(compiler_id(cxx) + content).hexdigest()[:20]}.o"
    if obj.exists():
        os.utime(obj)
    else:
        tmp = obj.with_suffix(f".{os.getpid()}-{threading.get_ident()}.tmp.o")
        if c := command(tmp):
            run(c)
        if obj.exists():        # another process was faster, and may be linking its file right now
            tmp.unlink()
        else:
            mark = digest(tmp)
            try:
                os.replace(tmp, obj)
                obj.with_suffix(".sum").write_text(mark)
            except PermissionError:
                if not obj.exists():
                    raise
                tmp.unlink(missing_ok=True)
    return obj


@functools.lru_cache(None)
def library_headers(cxx, names):
    """What the headers of C libraries say: the object files depend on their version."""
    if not names:
        return b""
    found = subprocess.run([cxx, "-x", "c++", "-M", *[x for n in names for x in ("-include", n)], os.devnull], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    paths = [Path(p.replace("\\ ", " ")) for p in re.findall(r"(?:\\ |\S)+", found.replace("\\\n", " "))]
    wanted = [Path(n) for n in names]
    return b"".join(p.read_bytes() for p in paths if any(p.parts[-len(w.parts):] == w.parts for w in wanted) and p.exists())


# What a profile turns on makes copies of loops and functions. A program of many modules waits for its own code most of the time: less of it is faster.
NO_COPIES = ["-fno-unroll-loops", "-fno-peel-loops", "-fno-tracer", "-fno-ipa-cp-clone", "-fno-split-loops", "-fno-unswitch-loops", "-fno-gcse-after-reload", "-fno-tree-loop-vectorize", "-fno-tree-slp-vectorize"]


class Profile:
    """A program built twice: the first counts how often each part of it runs, the second is made for what the first has counted."""
    def __init__(self, folder, modules=True):
        self.folder, self.counting, self.modules = Path(folder), True, modules          # modules: or only the runtime

    def object(self, name, content, command, library):
        obj = self.folder / f"{name}-{hashlib.sha256(content).hexdigest()[:12]}.o"         # the counts are in a file with the same name
        c = [str(x) for x in command(obj)]
        # Of libraries, what did not run stays small, as without a profile.
        c[1:1] = ["-fprofile-generate", "-fprofile-update=prefer-atomic", "-DVIPER_COUNTING"] if self.counting else ["-fprofile-use", *NO_COPIES, "-fprofile-correction", "-Wno-missing-profile", *([] if library else ["-fprofile-partial-training"])]
        run(c)
        return obj


def cached_object(cxx, source, deps, profile=None):
    text = source.read_text(encoding="utf-8")
    libraries = tuple(n for n in ("zlib.h", "bzlib.h", "lzma.h") if f"#include <{n}>" in text) + (("openssl/opensslv.h",) if "#include <openssl/" in text else ())
    content = library_headers(cxx, libraries) + " ".join([*FLAGS, table_dir().name]).encode() + b"".join(f.read_bytes() for f in sorted([source, *deps]))
    # __FILE__, which some macros of OpenSSL mention, must not tell where Viper is on this machine.
    command = lambda out: [cxx, *FLAGS, f"-fmacro-prefix-map={plain(RUNTIME)}{os.sep}=", "-I", table_dir(), "-c", source, "-o", out]
    return profile.object(source.stem, content, command, False) if profile else cached(cxx, source.stem, b"no paths" + content, command)


def in_use(folder):
    """For clean_cache: another build may be about to need it."""
    if time.time() - folder.stat().st_mtime > 60:
        try:
            os.utime(folder)
        except OSError:
            pass
    return folder


def header_dir(cxx, flags):
    """Folder with the runtime header, precompiled for `flags`."""
    hpp = (RUNTIME / "viper_rt.hpp").read_bytes()
    d = cache_dir() / ("header-" + hashlib.sha256(compiler_id(cxx) + " ".join(flags).encode() + hpp).hexdigest()[:16])
    if not d.exists():
        tmp = Path(tempfile.mkdtemp(dir=cache_dir()))
        (tmp / "viper_rt.hpp").write_bytes(hpp)
        run([cxx, *flags, "-x", "c++-header", tmp / "viper_rt.hpp", "-o", tmp / "viper_rt.hpp.gch"])
        try:
            os.rename(tmp, d)
        except OSError:         # another process was faster
            shutil.rmtree(tmp, ignore_errors=True)
    return in_use(d)


def flags_for(cxx, unit):
    """Libraries are compiled for size. The first releases of GCC 16.2 of MSYS2 then call constructors that are nowhere, unless told not to merge them."""
    if not unit.library:
        return FLAGS
    return [f if f != "-O2" else "-Os" for f in FLAGS] + ([] if b"clang" in compiler_id(cxx) else ["-fno-declone-ctor-dtor"])


def unit_object(cxx, unit, tmp, profile=None):
    flags = FLAGS if profile else flags_for(cxx, unit)
    code = '#include "viper_rt.hpp"\n' + unit.code
    name = re.sub(r"\W", "_", unit.name, flags=re.A)

    def command(out):
        src = Path(tmp) / f"{name}_{hashlib.sha256((unit.name + unit.code).encode()).hexdigest()[:12]}{'' if unit.library else '_main'}.cpp"
        src.write_text(code, encoding="utf-8")
        return [cxx, *flags, "-I", header_dir(cxx, tuple(flags)), "-c", src, "-o", out]
    if profile:
        return profile.object(name, (unit.name + unit.code).encode(), command, unit.library)
    if unit.library:
        return cached(cxx, "lib-" + name, " ".join(flags).encode() + (RUNTIME / "viper_rt.hpp").read_bytes() + code.encode(), command)
    obj = Path(tmp) / f"{name}_{abs(hash(unit.code))}.o"
    run(command(obj))
    return obj


def clean_cache(megabytes=2000):
    """Keeps the cache within a size (VIPER_CACHE_MB), dropping what has not been used for longest. Files of the last hour stay: another build may need them."""
    room, old = int(os.environ.get("VIPER_CACHE_MB") or megabytes) * 1_000_000, time.time() - 3600
    files = []
    for f in os.scandir(cache_dir()):
        try:
            when = f.stat().st_mtime
            if f.name.endswith(".o"):
                files.append((when, f.stat().st_size, f.path))
            elif f.name.startswith(("header-", "tables-")):
                files.append((when, sum(x.stat().st_size for x in os.scandir(f.path)), f.path))
            elif f.name.startswith("tmp") and when < time.time() - 86400:           # left by a build that was interrupted
                shutil.rmtree(f.path, ignore_errors=True)
        except OSError:                                                              # another build is cleaning too
            pass
    for when, size, path in sorted(files, reverse=True):
        room -= size
        if room < 0 and when < old:
            try:
                if os.path.isdir(path):
                    gone = tempfile.mkdtemp(dir=cache_dir())                         # all at once: half a folder would look whole
                    os.rename(path, os.path.join(gone, "old"))
                    shutil.rmtree(gone, ignore_errors=True)
                else:
                    os.unlink(path)
                    Path(path).with_suffix(".sum").unlink(missing_ok=True)
            except OSError:
                pass


def runtime_object(cxx, profile=None):
    source, deps = RUNTIME / "viper_rt.cpp", [RUNTIME / "viper_rt.hpp", *RUNTIME.glob("rt_*.inc")]
    if profile or b"clang" in compiler_id(cxx) or os.environ.get("VIPER_CXXFLAGS") or os.environ.get("VIPER_TRAINED") == "0":
        return cached_object(cxx, source, deps, profile)
    return trained_runtime(cxx, source, deps)


def trained_runtime(cxx, source, deps):
    """The runtime made for what programs do most, which train.py shows: they are a fifth faster. Once for every compiler and version of Viper."""
    program = RUNTIME / "train.py"
    content = b"".join([" ".join([*FLAGS, *NO_COPIES, table_dir().name]).encode(), *(f.read_bytes() for f in sorted([source, *deps])), program.read_bytes()])

    def command(out):
        print("Preparing the runtime for this C++ compiler, only this time: it takes some minutes...", file=sys.stderr, flush=True)
        import compiler
        try:
            with tempfile.TemporaryDirectory() as tmp:
                profile, exe = Profile(tmp, modules=False), Path(tmp) / "train.exe"
                link(compiler.translate(program)[0], exe, profile)
                if code := subprocess.run([str(exe)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
                    raise BuildError(f"it ended with code {code}")
                profile.counting = False
                shutil.move(cached_object(cxx, source, deps, profile), out)
        except (BuildError, OSError) as e:             # a machine that does not run new programs, for example
            print(f"This did not work ({str(e)[:300]}): programs will be a little slower.", file=sys.stderr, flush=True)
            shutil.copy(cached_object(cxx, source, deps), out)
    return cached(cxx, "trained", content, command)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop_damaged(objs):
    """Removes from the cache the object files that are not as they were written; True if there were any. For when a link fails: the linker takes half a file for a good one."""
    def whole(o):
        try:
            return o.with_suffix(".sum").read_text() == digest(o)
        except (OSError, ValueError):
            return False
    kept = [o for o in objs if o.parent == cache_dir()]
    with concurrent.futures.ThreadPoolExecutor(jobs()) as pool:
        bad = [o for o, ok in zip(kept, pool.map(whole, kept)) if not ok]
    for o in bad:
        o.unlink(missing_ok=True)
    return bool(bad)


def build(units, exe_path, training=()):
    """Compile translation units to an executable. Library modules are compiled once and kept in the cache.

    training: lists of arguments. The program runs once with each, and is then built again for what it did."""
    if training:
        return build_trained(units, Path(exe_path), training)
    try:
        link(units, exe_path)
    except DamagedCache:
        link(units, exe_path)
    clean_cache()


def build_trained(units, exe, training):
    if b"clang" in compiler_id(find_compiler()):
        raise BuildError("--train needs g++")
    first = exe.with_name(f"{exe.stem}-train{'.exe' if sys.platform == 'win32' else exe.suffix}")            # beside the program, whose files it may look for
    with tempfile.TemporaryDirectory() as tmp:
        profile = Profile(tmp)
        try:
            link(units, first, profile)
            for args in training:
                if code := subprocess.run([str(first.resolve()), *args]).returncode:
                    raise BuildError(f"--train: the program ended with code {code}")
        finally:
            first.unlink(missing_ok=True)
        profile.counting = False
        link(units, exe, profile)


def drop_empty_functions(exe):
    """Take the functions without code out of the table with which Windows handles exceptions.

    GCC 16 writes them for halves of functions that can never run, at the address where another one begins: the search could stop there, and an exception would end the program."""
    data = bytearray(exe.read_bytes())
    pe = struct.unpack_from("<I", data, 60)[0]
    count, optional = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    entry = pe + 24 + 112 + 8 * 3
    if data[pe:pe + 6] != b"PE\0\0\x64\x86" or not (size := struct.unpack_from("<I", data, entry + 4)[0]):
        return                                          # the entries of ARM64 are different
    at = struct.unpack_from("<I", data, entry)[0]
    sections = [struct.unpack_from("<8xIIII", data, pe + 24 + optional + 40 * i) for i in range(count)]
    start = next(at - address + offset for _, address, length, offset in sections if address <= at < address + length)
    table = [bytes(data[i:i + 12]) for i in range(start, start + size, 12)]
    kept = b"".join(x for x in table if x[:4] != x[4:8])
    if len(kept) < size:
        data[start:start + size] = kept.ljust(size, b"\0")
        struct.pack_into("<I", data, entry + 4, len(kept))
        exe.write_bytes(data)


def link(units, exe_path, profile=None):
    cxx = find_compiler()
    import cmodules
    own = profile if profile and profile.modules else None
    names = [n for n in used_extensions(units[-1].code) if n in EXTENSIONS]         # the others are modules in C of packages
    c_libs = [x for m in units[-1].in_c for x in m.libs]
    for flags in {tuple(FLAGS if own else flags_for(cxx, u)) for u in units}:
        header_dir(cxx, flags)
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(jobs()) as pool:
        tasks = [pool.submit(runtime_object, cxx, profile)]
        tasks += [pool.submit(cached_object, cxx, RUNTIME / EXTENSIONS[n][0], [*RUNTIME.glob("*.hpp"), *(RUNTIME.glob("capi/*.h") if n == "_capi" else ()), *RUNTIME.glob(EXTENSIONS[n][0][4:-4] + "_*.inc")], own) for n in names]
        in_c = concurrent.futures.ThreadPoolExecutor(len(units[-1].in_c) or 1)       # they wait for compilations of the other pool
        in_c_tasks = [in_c.submit(cmodules.module_objects, cxx, m, pool.map) for m in units[-1].in_c]
        in_c.shutdown(wait=False)
        big_first = sorted(units, key=lambda u: -len(u.code))
        tasks += [pool.submit(unit_object, cxx, u, tmp, own) for u in big_first]
        try:
            objs = [t.result() for t in tasks] + [o for t in in_c_tasks for o in t.result()]
        except BuildError:
            pool.shutdown(cancel_futures=True)
            raise
        listing = Path(tmp) / "objects.txt"         # the command line could get too long
        listing.write_text("\n".join('"' + plain(o).as_posix() + '"' for o in objs), encoding="utf-8")
        exe, made = Path(exe_path), Path(tmp) / "program.exe"          # its name may have letters the linker does not know
        try:
            run([cxx, f"@{plain(listing)}", "-s", *(["-fprofile-generate"] if profile and profile.counting else []), "-o", made, *c_libs, *ext_libs(names), *LINK])
        except BuildError:
            if drop_damaged(objs):
                raise DamagedCache from None
            raise
        if sys.platform == "win32":
            drop_empty_functions(made)
        shutil.move(made, exe.with_name(exe.name + ".exe") if sys.platform == "win32" and "." not in exe.name else exe)


def standalone(units):
    """Inline the runtime so the result is a single self-contained .cpp file."""
    if units[-1].in_c:
        raise BuildError("the program contains modules written in C, so it cannot be a single .cpp file: build the executable instead")
    done = set()

    def expand(path):
        """The text of `path` with Viper's own headers in place of their #include, each only once."""
        def include(m):
            f = RUNTIME / m[1]
            if not f.exists():
                f = table_dir() / m[1]
            if f in done:
                return ""
            if m[1] != "ext_regex.hpp":              # each extension that has it needs it in its own namespace
                done.add(f)
            return expand(f)
        text = path.read_text(encoding="utf-8").replace("#pragma once\n", "")
        return re.sub(r'^#include "([^"]+)".*\n', include, text, flags=re.M)
    cpp = expand(RUNTIME / "viper_rt.cpp")
    names = used_extensions(units[-1].code)
    for n in names:
        # Each in a namespace of its own, without its macros after it: the files use the same short names.
        text = expand(RUNTIME / EXTENSIONS[n][0])
        text = text.replace("namespace vp {\n", f"namespace vp {{ namespace x{n} {{\n", 1)
        end = text.rindex("}")
        text = text[:end] + f"}} V mod_{n.lstrip('_')}() {{ return x{n}::mod_{n.lstrip('_')}(); }} }}" + text[end + 1:]
        macros = dict.fromkeys(re.findall(r"^[ \t]*#[ \t]*define[ \t]+(\w+)", text, re.M))
        cpp += "\n" + text + "".join(f"#undef {x}\n" for x in macros)
    cpp = f"// Build with: g++ {' '.join([*FLAGS, 'FILE.cpp', '-o', 'FILE', *ext_libs(names), *LINK])}\n" + cpp
    code = "\n".join(u.code for u in units)
    return cpp + "\n" + code
