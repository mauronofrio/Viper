"""Signals: the runtime takes note of them and calls the handler on the main thread. The handler gets None as its frame."""
import _viper
import enum
import sys


class Signals(enum.IntEnum):
    SIGINT = 2
    SIGILL = 4
    SIGFPE = 8
    SIGSEGV = 11
    SIGTERM = 15
    if sys.platform == "win32":
        SIGBREAK = 21
        SIGABRT = 22
        CTRL_C_EVENT = 0
        CTRL_BREAK_EVENT = 1
    else:
        SIGHUP = 1
        SIGQUIT = 3
        SIGABRT = 6
        SIGKILL = 9
        SIGPIPE = 13
        SIGALRM = 14


class Handlers(enum.IntEnum):
    SIG_DFL = 0
    SIG_IGN = 1


SIGINT, SIGILL, SIGFPE, SIGSEGV, SIGTERM, SIGABRT = Signals.SIGINT, Signals.SIGILL, Signals.SIGFPE, Signals.SIGSEGV, Signals.SIGTERM, Signals.SIGABRT
SIG_DFL, SIG_IGN = Handlers.SIG_DFL, Handlers.SIG_IGN
if sys.platform == "win32":
    SIGBREAK, CTRL_C_EVENT, CTRL_BREAK_EVENT = Signals.SIGBREAK, Signals.CTRL_C_EVENT, Signals.CTRL_BREAK_EVENT
else:
    SIGHUP, SIGQUIT, SIGKILL, SIGPIPE, SIGALRM = Signals.SIGHUP, Signals.SIGQUIT, Signals.SIGKILL, Signals.SIGPIPE, Signals.SIGALRM


def default_int_handler(signalnum, frame, /): raise KeyboardInterrupt


NSIG = 23 if sys.platform == "win32" else 65
_handlers = {SIGINT: default_int_handler}
_WORDS = {2: "Interrupt", 4: "Illegal instruction", 8: "Floating-point exception", 11: "Segmentation fault", 15: "Terminated",
          21: "Break", 22: "Aborted"} if sys.platform == "win32" else {
          1: "Hangup", 2: "Interrupt", 3: "Quit", 4: "Illegal instruction", 6: "Aborted", 8: "Floating point exception",
          9: "Killed", 11: "Segmentation fault", 13: "Broken pipe", 14: "Alarm clock", 15: "Terminated"}


def _check(signalnum):
    if not hasattr(signalnum, "__index__"):
        raise TypeError(f"'{type(signalnum).__name__}' object cannot be interpreted as an integer")
    if not 1 <= signalnum < NSIG:
        raise ValueError("signal number out of range")
    return int(signalnum)


def getsignal(signalnum, /): return _handlers.get(_check(signalnum), SIG_DFL)


def signal(signalnum, handler, /):
    if not hasattr(signalnum, "__index__"):
        _check(signalnum)
    if sys.platform == "win32" and signalnum not in valid_signals():
        raise ValueError("invalid signal value")
    n = _check(signalnum)
    if handler == SIG_DFL or handler == SIG_IGN:
        handler = Handlers(int(handler))
    elif not callable(handler):
        raise TypeError("signal handler must be signal.SIG_IGN, signal.SIG_DFL, or a callable object")
    old = getsignal(n)
    _viper.sig_set(n, int(handler) if isinstance(handler, Handlers) else handler)
    _handlers[n] = handler
    return old


def raise_signal(signalnum, /): _viper.sig_raise(signalnum)
def strsignal(signalnum, /): return _WORDS.get(_check(signalnum))


def valid_signals():
    return {Signals(n) for n in _WORDS}
