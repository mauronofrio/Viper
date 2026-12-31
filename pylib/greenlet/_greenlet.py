"""The compiled half of greenlet (Copyright (c) Armin Rigo, Christian Tismer and contributors, MIT license), made for Viper.

The stacks and the switches are in runtime/ext_fiber.cpp. Of a suspended greenlet the frames cannot be seen: gr_frame raises NotImplementedError.
"""
import _fiber
import _thread
import contextvars
from types import TracebackType

GREENLET_USE_GC = True
GREENLET_USE_TRACING = True
GREENLET_USE_CONTEXT_VARS = True
GREENLET_USE_STANDARD_THREADING = True
CLOCKS_PER_SEC = 1000
_C_API = None


class error(Exception):
    __module__ = "greenlet"


class GreenletExit(BaseException):
    __module__ = "greenlet"


_nothing = object()
getcurrent = _fiber.getcurrent
settrace = _fiber.settrace
gettrace = _fiber.gettrace


def _raised(t, v, tb):
    """The exception that throw(t, v, tb) raises."""
    if tb is not None and not isinstance(tb, TracebackType):
        raise TypeError("throw() third argument must be a traceback object")
    if isinstance(t, type) and issubclass(t, BaseException):
        if v is None:
            e = t()
        elif isinstance(v, t):
            e = v
        else:
            e = t(*v) if isinstance(v, tuple) else t(v)
    elif isinstance(t, BaseException):
        if v is not None:
            raise TypeError("instance exception may not have a separate value")
        e = t
    else:
        raise TypeError(f"exceptions must be classes, or instances, not {type(t).__name__}")
    e.__traceback__ = tb
    return e


class greenlet:
    """greenlet(run=None, parent=None) -> greenlet

Creates a new greenlet object (without running it).

 - *run* -- The callable to invoke.
 - *parent* -- The parent greenlet. The default is the current greenlet."""
    __module__ = "greenlet"
    __slots__ = ("_g", "__dict__", "__weakref__")
    GreenletExit = GreenletExit
    error = error

    def __new__(cls, *args, **kwargs):
        me = object.__new__(cls)
        me._g = _fiber.new()
        if _ready:
            _fiber.attach(me)
        return me

    def __init__(self, run=_nothing, parent=None):
        if run is not _nothing:
            _fiber.set_run(self, run)
        if parent is not None:
            _set_parent(self, parent)

    def __del__(self):
        _fiber.kill(self)

    def __bool__(self):
        return _fiber.active(self)

    def __getstate__(self):
        raise TypeError(f"cannot serialize '{_full_name(self)}' object")

    def __repr__(self):
        active, started, main, dead, over, current, thread = _fiber.state(self)
        head = f"<{_full_name(self)} object at 0x{id(self):016X} (otid=0x{thread:016X})"
        if dead:
            return f"{head} {'(thread exited) ' if over else ''}dead>"
        where = " (thread exited)" if over else " current" if current else " suspended" if started else ""
        return f"{head}{where}{' active' if active else ''}{' started' if started else ' pending'}{' main' if main else ''}>"

    @property
    def dead(self):
        return _fiber.state(self)[3]

    @property
    def run(self):
        r = _fiber.run(self)
        if r is ...:
            raise AttributeError("run")
        return r

    @run.setter
    def run(self, value):
        _fiber.set_run(self, value)

    @run.deleter
    def run(self):
        _fiber.set_run(self, ...)

    @property
    def parent(self):
        return _fiber.parent(self)

    @parent.setter
    def parent(self, value):
        _set_parent(self, value)

    @parent.deleter
    def parent(self):
        raise AttributeError("can't delete attribute")

    @property
    def gr_context(self):
        return _fiber.context(self)

    @gr_context.setter
    def gr_context(self, value):
        _fiber.set_context(self, value)

    @gr_context.deleter
    def gr_context(self):
        raise AttributeError("can't delete context attribute")

    @property
    def gr_frame(self):
        active, started, main, dead, over, current, thread = _fiber.state(self)
        if active and not current:
            raise NotImplementedError("Viper: the frames of a suspended greenlet are not available")
        return None

    @property
    def _stack_saved(self):
        return 0


def _full_name(g):
    t = type(g)
    return "greenlet.greenlet" if t is greenlet else t.__name__


def _set_parent(g, parent):
    if not isinstance(parent, greenlet):
        raise TypeError(f"GreenletChecker: Expected any type of greenlet, not {type(parent).__name__}")
    _fiber.set_parent(g, parent)


for _n in ("getcurrent", "settrace", "gettrace"):
    setattr(greenlet, _n, staticmethod(globals()[_n]))
_ready = False
_fiber.setup(greenlet, GreenletExit, error, contextvars.Context, _raised)
_fiber.getcurrent()
_ready = True
_thread._at_end.insert(0, _fiber.over)
_locals = {}
_clocks = 0


def set_thread_local(key, value):
    _locals[key] = value


def get_pending_cleanup_count():
    return _fiber.waiting()


def get_total_main_greenlets():
    return _fiber.homes()


def get_clocks_used_doing_optional_cleanup():
    return _clocks


def enable_optional_cleanup(flag):
    global _clocks
    _clocks = (_clocks or 0) if flag else None
