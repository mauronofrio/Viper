import hashlib
import sys
from ctypes import _endian  # noqa: F401
from _ctypes import CTYPES_MAX_ARGCOUNT
from sqlite3.__main__ import main as sqlite_main
from sysconfig.__main__ import _main as sysconfig_main

h = sys.hash_info
print(h.width, h.modulus, h.inf, h.nan, h.imag, h.algorithm, h.hash_bits, h.seed_bits, h.cutoff, type(h).__name__)
print(CTYPES_MAX_ARGCOUNT, callable(sqlite_main), callable(sysconfig_main))
print(getattr(hashlib, "__get_builtin_constructor")("sha256")(b"a").hexdigest()[:8])


def hook(*args, **kw):
    print("hook", args, kw)
    return 5


sys.breakpointhook = hook
print(breakpoint(1, a=2), breakpoint())
del sys.breakpointhook
try: breakpoint()
except RuntimeError as e: print(e)
b = breakpoint
print(b.__name__, type(b).__name__)
