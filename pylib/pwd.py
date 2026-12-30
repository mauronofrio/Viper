"""CPython's pwd: the users of the system."""
import os

import _structseq
import _unix

struct_passwd = _structseq.make("struct_passwd", "pwd", "pw_name pw_passwd pw_uid pw_gid pw_gecos pw_dir pw_shell")


def _entry(t): return struct_passwd([os.fsdecode(x) if isinstance(x, bytes) else x for x in t])


def _id(x, what):
    """A user or group number; None: no such number can be."""
    if not hasattr(type(x), "__index__"):
        raise TypeError(f"{what} should be integer, not {type(x).__name__}")
    n = x.__index__()
    if n == -1:
        return 0xFFFFFFFF
    return n if 0 <= n <= 0xFFFFFFFF else None


def getpwuid(uid, /):
    n = _id(uid, "uid")
    if n is None:
        raise KeyError("getpwuid(): uid not found")
    t = _unix.getpwuid(n)
    if t is None:
        raise KeyError(f"getpwuid(): uid not found: {-1 if n == 0xFFFFFFFF else n}")
    return _entry(t)


def getpwnam(name, /):
    if not isinstance(name, str):
        raise TypeError(f"getpwnam() argument must be str, not {'None' if name is None else type(name).__name__}")
    t = _unix.getpwnam(os.fsencode(name))
    if t is None:
        raise KeyError(f"getpwnam(): name not found: {name!r}")
    return _entry(t)


def getpwall(): return [_entry(t) for t in _unix.getpwall()]
