"""Context variables. Every thread starts with an empty context."""
from collections.abc import Mapping as _Mapping

import _lock
import _thread

_none = object()
_context = _lock.context        # the one of this thread
_thread._at_end.append(_lock.drop_context)


class Token:
    class _Missing:
        def __repr__(self): return "<Token.MISSING>"

    MISSING = _Missing()

    def __init__(self, var, old, context): self.var, self.old_value, self._context, self._used = var, old, context, False
    def __repr__(self): return f"<Token{' used' if self._used else ''} var={self.var!r} at 0x{id(self):016X}>"


class ContextVar:
    def __init__(self, name, *, default=_none):
        if not isinstance(name, str):
            raise TypeError("context variable name must be a str")
        self.name, self._default = name, default

    def get(self, default=_none, /):
        v = _context()._data.get(self, _none)
        if v is _none:
            v = self._default if default is _none else default
        if v is _none:
            raise LookupError(self)
        return v

    def set(self, value, /):
        c = _context()
        t = Token(self, c._data.get(self, Token.MISSING), c)
        c._own()[self] = value
        return t

    def reset(self, token, /):
        if not isinstance(token, Token):
            raise TypeError(f"expected an instance of Token, got {token!r}")
        if token._used:
            raise RuntimeError(f"{token!r} has already been used once")
        if token.var is not self:
            raise ValueError(f"{token!r} was created by a different ContextVar")
        c = _context()
        if token._context is not c:
            raise ValueError(f"{token!r} was created in a different Context")
        token._used = True
        if token.old_value is Token.MISSING:
            c._own().pop(self, None)
        else:
            c._own()[self] = token.old_value

    def __repr__(self):
        d = "" if self._default is _none else f" default={self._default!r}"
        return f"<ContextVar name={self.name!r}{d} at 0x{id(self):016X}>"

    def __class_getitem__(cls, x, /): return type(list[int])(cls, x)


class Context(_Mapping):
    def __init__(self): self._data, self._entered, self._shared = {}, False, False

    def _own(self):                 # its variables, about to change: copies have the same dict until then
        if self._shared:
            self._data, self._shared = self._data.copy(), False
        return self._data

    def run(self, f, /, *args, **kwargs):
        if self._entered:
            raise RuntimeError(f"cannot enter context: {self!r} is already entered")
        old, self._entered = _lock.swap_context(self), True
        try:
            return f(*args, **kwargs)
        finally:
            _lock.swap_context(old)
            self._entered = False

    def copy(self):
        c = Context()
        c._data = self._data
        c._shared = self._shared = True
        return c

    def __getitem__(self, var): return self._data[_check(var)]
    def __contains__(self, var): return _check(var) in self._data
    def __iter__(self): return iter(self._data)
    def keys(self): return iter(self._data)                    # iterators, not views
    def values(self): return iter(self._data.values())
    def items(self): return iter(self._data.items())
    def __len__(self): return len(self._data)
    def __hash__(self): return object.__hash__(self)
    def __repr__(self): return f"<_contextvars.Context object at 0x{id(self):016X}>"


def _check(var):
    if not isinstance(var, ContextVar):
        raise TypeError(f"a ContextVar key was expected, got {var!r}")
    return var


def copy_context(*args): return _lock.copy_context(*args)


_lock.setup_context(Context, ContextVar, Token, Token.MISSING, _none)
for _c in (Context, ContextVar, Token):
    _c.__module__ = "_contextvars"
