"""CPython's syslog: the system's log."""
import sys

import _unix

_host_constants_ = None
_open = False


def openlog(ident=None, logoption=0, facility=LOG_USER):
    global _open
    if ident is None:
        argv = getattr(sys, "argv", None)
        ident = argv[0].rpartition("/")[2] if argv and isinstance(argv[0], str) and argv[0] else None
    _unix.openlog(ident, logoption, facility)
    _open = True


def syslog(*args):
    if len(args) not in (1, 2):
        raise TypeError("syslog.syslog requires 1 to 2 arguments")
    priority, message = args if len(args) == 2 else (LOG_INFO, args[0])
    if not isinstance(message, str):
        raise TypeError(f"syslog() argument {len(args)} must be str, not {'None' if message is None else type(message).__name__}")
    if not _open:
        openlog()
    _unix.syslog(priority, message)


def closelog():
    global _open
    if _open:
        _unix.closelog()
        _open = False


def setlogmask(maskpri, /): return _unix.setlogmask(maskpri)
def LOG_MASK(pri, /): return 1 << pri
def LOG_UPTO(pri, /): return (1 << pri + 1) - 1
