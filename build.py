"""Compiles generated C++ into an executable, caching the prebuilt runtime."""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent / "runtime"
FLAGS = ["-std=c++20", "-O2", "-w", "-fno-threadsafe-statics"]


class BuildError(Exception):
    pass


def find_compiler():
    cands = [os.environ.get("CXX"), "g++", "clang++"]
    for c in cands:
        if c and shutil.which(c):
            return shutil.which(c)
    raise BuildError("no C++20 compiler found: install g++ >= 11 or clang++ >= 15, or set CXX")


def cache_dir():
    base = os.environ.get("VIPER_CACHE")
    if not base:
        root = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else os.environ.get("XDG_CACHE_HOME")
        base = Path(root) / "viper" if root else Path.home() / ".cache" / "viper"
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise BuildError("C++ compiler failed (this is a Viper bug, please report it):\n" + r.stderr[:4000])


def runtime_object(cxx):
    h = hashlib.sha256((cxx + " ".join(FLAGS)).encode())
    h.update(subprocess.run([cxx, "--version"], capture_output=True).stdout)
    for f in sorted(RUNTIME.iterdir()):
        h.update(f.read_bytes())
    obj = cache_dir() / f"rt-{h.hexdigest()[:16]}.o"
    if not obj.exists():
        tmp = obj.with_suffix(f".{os.getpid()}.tmp.o")
        run([cxx, *FLAGS, "-c", RUNTIME / "viper_rt.cpp", "-o", tmp])
        os.replace(tmp, obj)
    return obj


def build(cpp_path, exe_path):
    """Compile generated code (which includes viper_rt.hpp) to an executable."""
    cxx = find_compiler()
    link = ["-static", "-Wl,--stack,536870912"] if sys.platform == "win32" else ["-pthread"]
    run([cxx, *FLAGS, "-I", RUNTIME, cpp_path, runtime_object(cxx), "-o", exe_path, *link])


def standalone(code):
    """Inline the runtime so the result is a single self-contained .cpp file."""
    hpp = (RUNTIME / "viper_rt.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "")
    cpp = (RUNTIME / "viper_rt.cpp").read_text(encoding="utf-8").replace('#include "viper_rt.hpp"\n', hpp)
    for f in RUNTIME.glob("*.inc"):
        cpp = cpp.replace(f'#include "{f.name}"\n', f.read_text(encoding="utf-8"))
    return cpp + "\n" + code
