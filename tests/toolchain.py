"""Tells which compiler this machine has and how a small program links with it. For CI, when a build fails only there."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

NAME = "_ZNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEC"


def out(*command):
    r = subprocess.run([str(x) for x in command], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout + r.stderr


cxx = Path(build.find_compiler())
nm = cxx.with_name("nm" + cxx.suffix)
print(cxx, out(cxx, "--version").splitlines()[0], "| ld", out(cxx, "-Wl,--version").splitlines()[0])
lib = out(cxx, "-print-file-name=libstdc++.a").strip()
print(lib, [x for x in out(nm, "-A", lib).splitlines() if NAME in x and "OS4_" in x and " T " in x or NAME in x and "OS4_" in x and " U " in x][:6])
with tempfile.TemporaryDirectory() as tmp:
    r = out(sys.executable, ROOT / "viper.py", ROOT / "tests/cases/slots.py", "-o", Path(tmp) / "slots.exe")
    print(r[:200], len(r))
    print("\n".join(x[-330:] for x in r.splitlines() if "undefined" in x)[:1200])
    for o in sorted(build.cache_dir().glob("*.o"))[:400]:
        if o.name.startswith(("viper_rt", "lib-typing", "lib-types", "ext_accel")):
            print(o.name, [x.strip() for x in out(nm, o).splitlines() if NAME in x and "OS4_" in x])
    log = out(cxx, "-v", "-static", "-x", "c++", "-c", "-Os", "-std=c++20", "-o", Path(tmp) / "a.o", "-include", "string", "-")
    print(log[-1500:])
sys.exit("undefined" in r)
