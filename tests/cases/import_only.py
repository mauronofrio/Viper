import subprocess, platform, signal, inspect, importlib.machinery, builtins
print(subprocess.PIPE, subprocess.CalledProcessError(3, "cmd"), issubclass(subprocess.TimeoutExpired, subprocess.SubprocessError))
print(platform.python_version(), platform.python_version_tuple()[0], platform.system(), callable(builtins.exec), hasattr(builtins, "eval"))
s = importlib.machinery.ModuleSpec("a.b", None); print(s, s.parent, importlib.machinery.SOURCE_SUFFIXES[0])
class R:
    __reduce__ = object.__reduce__
print(callable(R().__reduce__), callable(object.__reduce_ex__))
import sys
if sys.platform == "win32":
    w = sys.getwindowsversion(); print(w[:3], w.major, w.build, w.product_type, platform.release(), platform.version(), platform.machine())
try:
    from ctypes import windll
    print("ctypes" if len(sys.argv) > 5 else "")
except ImportError: print()
