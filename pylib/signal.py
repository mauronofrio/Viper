"""Signal numbers and default handling. Handlers written in Python are not supported."""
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


def getsignal(signalnum, /): return default_int_handler if signalnum == 2 else SIG_DFL


def signal(signalnum, handler, /):
    old = getsignal(signalnum)
    if handler != old:
        raise NotImplementedError("Viper does not support changing signal handlers")
    return old
