"""CPython's grp: the groups of the system."""
import os

import _structseq
import _unix
from pwd import _id

struct_group = _structseq.make("struct_group", "grp", "gr_name gr_passwd gr_gid gr_mem")


def _entry(t):
    name, word, gid, members = t
    return struct_group((os.fsdecode(name), os.fsdecode(word) if word is not None else None, gid, [os.fsdecode(m) for m in members]))


def getgrgid(id):
    n = _id(id, "gid")
    if n is None:
        raise OverflowError("gid is less than minimum" if id.__index__() < 2 ** 63 else "gid is greater than maximum")
    t = _unix.getgrgid(n)
    if t is None:
        raise KeyError(f"getgrgid(): gid not found: {-1 if n == 0xFFFFFFFF else n}")
    return _entry(t)


def getgrnam(name):
    if not isinstance(name, str):
        raise TypeError(f"getgrnam() argument 'name' must be str, not {'None' if name is None else type(name).__name__}")
    t = _unix.getgrnam(os.fsencode(name))
    if t is None:
        raise KeyError(f"getgrnam(): name not found: {name!r}")
    return _entry(t)


def getgrall(): return [_entry(t) for t in _unix.getgrall()]
