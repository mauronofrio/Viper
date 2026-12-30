"""CPython's resource: limits and use of the system's resources."""
import _structseq
import _unix

_host_constants_ = None
error = OSError
struct_rusage = _structseq.make("struct_rusage", "resource", "ru_utime ru_stime ru_maxrss ru_ixrss ru_idrss ru_isrss ru_minflt ru_majflt ru_nswap ru_inblock ru_oublock ru_msgsnd ru_msgrcv ru_nsignals ru_nvcsw ru_nivcsw")


def getrusage(who, /):
    try:
        return struct_rusage(_unix.getrusage(who))
    except OSError as e:
        if e.errno != 22:
            raise
    raise ValueError("invalid who parameter")


def _known(resource):
    if not 0 <= resource < 16:
        raise ValueError("invalid resource specified")


def _pair(limits):
    t = tuple(limits)
    if len(t) != 2:
        raise ValueError("expected a tuple of 2 integers")
    return t[0].__index__(), t[1].__index__()


def getrlimit(resource, /):
    _known(resource)
    return _unix.getrlimit(resource)


def setrlimit(resource, limits, /):
    _known(resource)
    soft, hard = _pair(limits)
    try:
        return _unix.setrlimit(resource, soft, hard)
    except OSError as e:
        if e.errno not in (1, 22):
            raise
        text = "not allowed to raise maximum limit" if e.errno == 1 else "current limit exceeds maximum limit"
    raise ValueError(text)


def prlimit(pid, resource, limits=None, /):
    _known(resource)
    if limits is not None:
        limits = _pair(limits)
    try:
        return _unix.prlimit(pid, resource, limits)
    except OSError as e:
        if e.errno != 22:
            raise
    raise ValueError("current limit exceeds maximum limit")


def getpagesize():
    import os
    return os.sysconf("SC_PAGESIZE")
