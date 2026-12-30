"""CPython's fcntl: control of file descriptors."""
import _unix
from _fildes import fildes as _fd

_host_constants_ = None


def _data(x):
    """The bytes of a text or buffer argument; None: it is a number."""
    if isinstance(x, int):
        return None
    if isinstance(x, str):
        return x.encode()
    try:
        return bytes(memoryview(x))
    except TypeError:
        return None


def fcntl(fd, cmd, arg=0, /):
    fd, b = _fd(fd), _data(arg)
    if b is None:
        if not hasattr(type(arg), "__index__"):
            raise TypeError("fcntl requires a file or file descriptor, an integer and optionally a third integer or a string")
        return _unix.fcntl(fd, cmd, arg.__index__())
    if len(b) > 1024:
        raise ValueError("fcntl string arg too long")
    return _unix.fcntl_data(fd, cmd, b)


def ioctl(fd, request, arg=0, mutate_flag=True, /):
    fd, b = _fd(fd), _data(arg)
    if b is None:
        if not hasattr(type(arg), "__index__"):
            raise TypeError("ioctl requires a file or file descriptor, an integer and optionally an integer or buffer argument")
        return _unix.ioctl(fd, request, arg.__index__())
    if not isinstance(arg, (str, bytes)) and mutate_flag:
        m = memoryview(arg)
        if not m.readonly:
            r, b = _unix.ioctl_data(fd, request, b)
            m.cast("B")[:] = b
            return r
    if len(b) > 1024:
        raise ValueError("ioctl string arg too long")
    return _unix.ioctl_data(fd, request, b)[1]


def flock(fd, operation, /): _unix.flock(_fd(fd), operation)


def lockf(fd, cmd, len=0, start=0, whence=0, /):
    fd = _fd(fd)
    if cmd == LOCK_UN:
        kind = F_UNLCK
    elif cmd & LOCK_SH:
        kind = F_RDLCK
    elif cmd & LOCK_EX:
        kind = F_WRLCK
    else:
        raise ValueError("unrecognized lockf argument")
    _unix.lockf(fd, kind, not cmd & LOCK_NB, len, start, whence)
