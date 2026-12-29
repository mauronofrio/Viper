"""Signals: the runtime takes note of them and calls the handler on the main thread. The handler gets None as its frame."""
import _viper
import enum
import sys


class Signals(enum.IntEnum):
    if sys.platform == "win32":
        SIGINT = 2
        SIGILL = 4
        SIGFPE = 8
        SIGSEGV = 11
        SIGTERM = 15
        SIGBREAK = 21
        SIGABRT = 22
        CTRL_C_EVENT = 0
        CTRL_BREAK_EVENT = 1
    else:
        SIGHUP = 1
        SIGINT = 2
        SIGQUIT = 3
        SIGILL = 4
        SIGTRAP = 5
        SIGABRT = 6
        SIGBUS = 7
        SIGFPE = 8
        SIGKILL = 9
        SIGUSR1 = 10
        SIGSEGV = 11
        SIGUSR2 = 12
        SIGPIPE = 13
        SIGALRM = 14
        SIGTERM = 15
        SIGSTKFLT = 16
        SIGCHLD = SIGCLD = 17
        SIGCONT = 18
        SIGSTOP = 19
        SIGTSTP = 20
        SIGTTIN = 21
        SIGTTOU = 22
        SIGURG = 23
        SIGXCPU = 24
        SIGXFSZ = 25
        SIGVTALRM = 26
        SIGPROF = 27
        SIGWINCH = 28
        SIGIO = SIGPOLL = 29
        SIGPWR = 30
        SIGSYS = 31
        SIGRTMIN = 34
        SIGRTMAX = 64


class Handlers(enum.IntEnum):
    SIG_DFL = 0
    SIG_IGN = 1


SIGINT, SIGILL, SIGFPE, SIGSEGV, SIGTERM, SIGABRT = Signals.SIGINT, Signals.SIGILL, Signals.SIGFPE, Signals.SIGSEGV, Signals.SIGTERM, Signals.SIGABRT
SIG_DFL, SIG_IGN = Handlers.SIG_DFL, Handlers.SIG_IGN
if sys.platform == "win32":
    SIGBREAK, CTRL_C_EVENT, CTRL_BREAK_EVENT = Signals.SIGBREAK, Signals.CTRL_C_EVENT, Signals.CTRL_BREAK_EVENT
else:
    SIGHUP, SIGQUIT, SIGKILL, SIGPIPE, SIGALRM = Signals.SIGHUP, Signals.SIGQUIT, Signals.SIGKILL, Signals.SIGPIPE, Signals.SIGALRM
    SIGTRAP, SIGBUS, SIGUSR1, SIGUSR2, SIGSTKFLT, SIGCHLD, SIGCONT, SIGSTOP, SIGTSTP, SIGTTIN, SIGTTOU = [Signals(n) for n in (5, 7, 10, 12, 16, 17, 18, 19, 20, 21, 22)]
    SIGURG, SIGXCPU, SIGXFSZ, SIGVTALRM, SIGPROF, SIGWINCH, SIGIO, SIGPWR, SIGSYS, SIGRTMIN, SIGRTMAX = [Signals(n) for n in (23, 24, 25, 26, 27, 28, 29, 30, 31, 34, 64)]
    SIGCLD, SIGPOLL = SIGCHLD, SIGIO


def default_int_handler(signalnum, frame, /): raise KeyboardInterrupt


NSIG = 23 if sys.platform == "win32" else 65
_handlers = {SIGINT: default_int_handler}
if sys.platform != "win32":
    _handlers[SIGPIPE] = _handlers[SIGXFSZ] = SIG_IGN
_WORDS = {2: "Interrupt", 4: "Illegal instruction", 8: "Floating-point exception", 11: "Segmentation fault", 15: "Terminated",
          21: "Break", 22: "Aborted"} if sys.platform == "win32" else {
          1: "Hangup", 2: "Interrupt", 3: "Quit", 4: "Illegal instruction", 5: "Trace/breakpoint trap", 6: "Aborted", 7: "Bus error", 8: "Floating point exception",
          9: "Killed", 10: "User defined signal 1", 11: "Segmentation fault", 12: "User defined signal 2", 13: "Broken pipe", 14: "Alarm clock", 15: "Terminated",
          16: "Stack fault", 17: "Child exited", 18: "Continued", 19: "Stopped (signal)", 20: "Stopped", 21: "Stopped (tty input)", 22: "Stopped (tty output)",
          23: "Urgent I/O condition", 24: "CPU time limit exceeded", 25: "File size limit exceeded", 26: "Virtual timer expired", 27: "Profiling timer expired",
          28: "Window changed", 29: "I/O possible", 30: "Power failure", 31: "Bad system call"}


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
def strsignal(signalnum, /):
    n = _check(signalnum)
    return f"Real-time signal {n - 34}" if n >= 34 else _WORDS.get(n)


def valid_signals():
    if sys.platform == "win32":
        return {Signals(n) for n in _WORDS}
    return {Signals(n) if n in _WORDS or n in (34, 64) else n for n in range(1, 65) if n not in (32, 33)}


if sys.platform != "win32":
    import _os

    def alarm(seconds, /): return _os.alarm(seconds)
    def siginterrupt(signalnum, flag, /): _check(signalnum)          # an interrupted call always starts again after the handler
    def set_wakeup_fd(fd, /, *, warn_on_full_buffer=True): return _os.wake_fd(fd)
