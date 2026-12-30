"""CPython's termios: control of terminals."""
import _unix
from _fildes import fildes as _fd

_host_constants_ = None


class error(Exception):
    __module__ = "termios"


def _call(f, *a):
    try:
        return f(*a)
    except OSError as e:
        n, text = e.errno, e.strerror
    raise error(n, text)


def tcgetattr(fd, /): return _call(_unix.tcgetattr, _fd(fd))


def tcsetattr(fd, when, attributes, /):
    fd = _fd(fd)
    if not isinstance(attributes, list) or len(attributes) != 7:
        raise TypeError("tcsetattr, arg 3: must be 7 element list")
    *numbers, cc = attributes
    numbers = [x.__index__() for x in numbers]
    if not isinstance(cc, list) or len(cc) != _unix.NCCS:
        raise TypeError(f"tcsetattr: attributes[6] must be {_unix.NCCS} element list")
    chars = []
    for x in cc:
        if isinstance(x, bytes) and len(x) == 1:
            chars.append(x[0])
        elif isinstance(x, int):
            chars.append(x & 255)
        else:
            raise TypeError("tcsetattr: elements of attributes must be characters or integers")
    _call(_unix.tcsetattr, fd, when, numbers, chars)


def tcsendbreak(fd, duration, /): _call(_unix.tcsendbreak, _fd(fd), duration)
def tcdrain(fd, /): _call(_unix.tcdrain, _fd(fd))
def tcflush(fd, queue, /): _call(_unix.tcflush, _fd(fd), queue)
def tcflow(fd, action, /): _call(_unix.tcflow, _fd(fd), action)
def tcgetwinsize(fd, /): return _call(_unix.get_winsize, _fd(fd))


def tcsetwinsize(fd, winsize, /):
    fd = _fd(fd)
    if not hasattr(type(winsize), "__getitem__") or isinstance(winsize, dict) or len(winsize) != 2:
        raise TypeError("tcsetwinsize, arg 2: must be a two-item sequence")
    rows, cols = winsize[0].__index__(), winsize[1].__index__()
    _call(_unix.get_winsize, fd)
    if not (0 <= rows <= 0xFFFF and 0 <= cols <= 0xFFFF):
        raise OverflowError("winsize value(s) out of range.")
    _call(_unix.set_winsize, fd, rows, cols)
