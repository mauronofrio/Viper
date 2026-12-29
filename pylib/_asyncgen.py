"""Asynchronous generators. The compiler loads this module when a program defines one or names anext().

The generated code gives a plain generator that marks the values of the program's own `yield`,
to tell them from what `await` passes to the event loop."""
import builtins
import sys

import _viper


_exit = object()      # the value of aclose()


class async_generator:
    __slots__ = ("_g", "ag_running", "_closed", "_hooked", "_finalizer", "__weakref__")

    def __init__(self, g, name):
        self._g = g
        self.ag_running = self._closed = self._hooked = False
        self._finalizer = None

    def _start(self):
        if not self._hooked:
            self._hooked = True
            first, self._finalizer = sys.get_asyncgen_hooks()
            if first is not None:
                first(self)

    def __aiter__(self): return self

    def __anext__(self):
        self._start()
        return async_generator_asend(self, None)

    def asend(self, value, /):
        self._start()
        return async_generator_asend(self, value)

    def athrow(self, typ, *rest):
        if rest:
            if len(rest) > 2:
                raise TypeError(f"athrow expected at most 3 arguments, got {len(rest) + 1}")
            _viper.warn("DeprecationWarning", "the (type, exc, tb) signature of athrow() is deprecated, use the single-arg signature instead.")
            val = rest[0]
            if val is not None:
                typ = val if isinstance(val, BaseException) else typ(val)
        self._start()
        return async_generator_athrow(self, typ)

    def aclose(self):
        self._start()
        return async_generator_athrow(self, _exit)

    def __del__(self):
        f, self._finalizer = self._finalizer, None
        if f is not None and not self._closed and self._g.gi_running is False and self._g.gi_frame is not None:
            f(self)

    @property
    def __name__(self): return self._g.__name__

    @__name__.setter
    def __name__(self, x): self._g.__name__ = x

    @__name__.deleter
    def __name__(self): del self._g.__name__

    @property
    def ag_frame(self): return None if self._closed else self._g.gi_frame

    @property
    def ag_code(self): return self._g.gi_code

    @property
    def ag_suspended(self): return not self._closed and not self.ag_running and self._g.gi_suspended

    @property
    def ag_await(self): return self._g.gi_yieldfrom

    def __class_getitem__(cls, x, /): return type(list[int])(cls, x)
    def __repr__(self): return f"<async_generator object {self.__qualname__} at 0x{id(self):016X}>"


def _set_qualname(self, x): self._g.__qualname__ = x
def _del_qualname(self): del self._g.__qualname__


async_generator.__module__ = "builtins"
_viper.class_put(async_generator, "__qualname__", property(lambda self: self._g.__qualname__, _set_qualname, _del_qualname))      # in the class body it would be the name of the class


class _Step:
    """What asend() and the others return: awaiting it runs the generator up to its next own `yield`."""
    __slots__ = ("_gen", "_value", "_state")

    def __init__(self, gen, value): self._gen, self._value, self._state = gen, value, 0      # 0 new, 1 running, 2 ended
    def __await__(self): return self
    def __iter__(self): return self
    def __next__(self): return self.send(None)

    def __del__(self):
        if not self._state:
            _viper.never_awaited(self._name(), self._gen.__qualname__)

    def _end(self): self._state, self._gen.ag_running = 2, False

    def _enter(self, who):
        if self._gen.ag_running:
            self._state = 2
            raise RuntimeError(f"{who}(): asynchronous generator is already running")

    def _unwrap(self, step, arg):
        gen = self._gen
        try:
            r = step(arg)
        except StopIteration:
            gen._closed = True
            self._end()
            raise StopAsyncIteration from None
        except BaseException as e:
            if isinstance(e, (StopAsyncIteration, GeneratorExit)):
                gen._closed = True
            self._end()
            raise
        if _viper.is_agen_value(r):
            self._end()
            raise StopIteration(_viper.agen_value(r))
        return r

    def close(self):
        if self._state == 2:
            return
        try:
            self.throw(GeneratorExit)
        except (StopIteration, StopAsyncIteration, GeneratorExit):
            return
        raise RuntimeError("coroutine ignored GeneratorExit")


class async_generator_asend(_Step):
    __slots__ = ()

    def _name(self): return "asend"

    def send(self, arg, /):
        if self._state == 2:
            raise RuntimeError("cannot reuse already awaited __anext__()/asend()")
        if self._state == 0:
            self._enter("anext")
            if arg is None:
                arg = self._value
            self._state = 1
        self._gen.ag_running = True
        if arg is not None and self._gen._g.gi_frame is None:
            arg = None
        return self._unwrap(self._gen._g.send, arg)

    def throw(self, typ, val=None, tb=None, /):
        if self._state == 2:
            raise RuntimeError("cannot reuse already awaited __anext__()/asend()")
        if self._state == 0:
            self._enter("anext")
            self._state, self._gen.ag_running = 1, True
        return self._unwrap(self._gen._g.throw, typ if val is None else val)


class async_generator_athrow(_Step):
    __slots__ = ()

    def _name(self): return "aclose" if self._value is _exit else "athrow"

    def _run(self, step, arg):
        if self._value is not _exit:
            return self._unwrap(step, arg)
        try:
            r = step(arg)
        except (StopAsyncIteration, StopIteration, GeneratorExit):
            self._end()
            raise StopIteration from None
        except BaseException:
            self._end()
            raise
        if _viper.is_agen_value(r):
            self._end()
            raise RuntimeError("async generator ignored GeneratorExit")
        return r

    def send(self, arg, /):
        gen = self._gen
        if self._state == 2:
            raise RuntimeError("cannot reuse already awaited aclose()/athrow()")
        if gen._g.gi_frame is None:
            self._state = 2
            raise StopIteration
        if self._state == 1:
            return self._run(gen._g.send, arg)
        self._enter(self._name())
        if gen._closed:
            self._state = 2
            raise StopAsyncIteration
        if arg is not None:
            raise RuntimeError("can't send non-None value to a just-started coroutine")
        self._state, gen.ag_running = 1, True
        if self._value is _exit:
            gen._closed = True
            return self._run(gen._g.throw, GeneratorExit)
        return self._run(gen._g.throw, self._value)

    def throw(self, typ, val=None, tb=None, /):
        if self._state == 2:
            raise RuntimeError("cannot reuse already awaited aclose()/athrow()")
        if self._state == 0:
            self._enter(self._name())
            self._state, self._gen.ag_running = 1, True
        return self._run(self._gen._g.throw, typ if val is None else val)


_viper.set_asyncgen(async_generator)
_none = object()


def anext(it, default=_none, /):
    f = getattr(type(it), "__anext__", None)
    if f is None:
        raise TypeError(f"'{type(it).__name__}' object is not an async iterator")
    step = f(it)
    return step if default is _none else _anext(step, default)


async def _anext(step, default):
    try:
        return await step
    except StopAsyncIteration:
        return default


builtins.anext = anext
