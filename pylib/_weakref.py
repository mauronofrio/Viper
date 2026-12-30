"""Weak references, over the ones of the runtime."""
import _viper


def _fixed(self, value=None): raise AttributeError("readonly attribute")


class ReferenceType:
    __slots__ = ("_w", "_h")

    def __new__(cls, o, callback=None, /, *args, **kw):
        if callback is None and cls is ReferenceType and (r := _viper.weak_same(o, cls)) is not None:
            return r
        self = object.__new__(cls)
        self._w = _viper.weak_new(o, callback, self)
        self._h = None
        return self

    def __init__(self, o, callback=None, /): pass

    __callback__ = property(lambda self: _viper.weak_callback(self._w), _fixed, _fixed)

    def __reduce_ex__(self, protocol): raise TypeError(f"cannot pickle '{type(self).__module__}.{type(self).__name__}' object")

    def __call__(self): return _viper.weak_get(self._w)

    def __eq__(self, o):
        if not isinstance(o, ReferenceType):
            return NotImplemented
        a, b = _viper.weak_get(self._w), _viper.weak_get(o._w)
        return self is o if a is None or b is None else a == b

    def __ne__(self, o):
        r = ReferenceType.__eq__(self, o)
        return r if r is NotImplemented else not r

    def __hash__(self):
        if self._h is None:
            o = _viper.weak_get(self._w)
            if o is None:
                raise TypeError("weak object has gone away")
            self._h = hash(o)
        return self._h

    def __repr__(self):
        o = _viper.weak_get(self._w)
        if o is None:
            return f"<weakref at 0x{id(self):016X}; dead>"
        name = getattr(o, "__name__", None)
        return f"<weakref at 0x{id(self):016X}; to '{type(o).__name__}' at 0x{id(o):016X}{f' ({name})' if isinstance(name, str) else ''}>"


ref = ReferenceType
ref.__name__ = "ReferenceType"


def _get(p):
    o = _viper.weak_get(object.__getattribute__(p, "_w"))
    if o is None:
        raise ReferenceError("weakly-referenced object no longer exists")
    return o


def _raw(x): return _get(x) if isinstance(x, ProxyType) else x


class ProxyType:
    __hash__ = None

    def __init__(self, o, callback=None): object.__setattr__(self, "_w", _viper.weak_new(o, callback, self))
    def __getattribute__(self, n): return getattr(_get(self), n)
    def __setattr__(self, n, v): setattr(_get(self), n, v)
    def __delattr__(self, n): delattr(_get(self), n)
    def __repr__(self):
        if _viper.weak_get(object.__getattribute__(self, "_w")) is None:
            return f"<weakproxy at 0x{id(self):016X}; dead>"
        return f"<weakproxy at 0x{id(self):016X} to {type(_get(self)).__name__} at 0x{id(_get(self)):016X}>"
    def __str__(self): return str(_get(self))
    def __bytes__(self): return bytes(_get(self))
    def __bool__(self): return bool(_get(self))
    def __len__(self): return len(_get(self))
    def __iter__(self): return iter(_get(self))
    def __next__(self):
        o = _get(self)
        if not hasattr(type(o), "__next__"):
            raise TypeError(f"Weakref proxy referenced a non-iterator '{type(o).__name__}' object")
        return next(o)
    def __reversed__(self): return reversed(_get(self))
    def __contains__(self, x): return x in _get(self)
    def __getitem__(self, k): return _get(self)[k]
    def __setitem__(self, k, v): _get(self)[k] = v
    def __delitem__(self, k): del _get(self)[k]
    def __neg__(self): return -_get(self)
    def __pos__(self): return +_get(self)
    def __abs__(self): return abs(_get(self))
    def __invert__(self): return ~_get(self)
    def __int__(self): return int(_get(self))
    def __float__(self): return float(_get(self))
    def __index__(self): return _get(self).__index__()
    def __eq__(self, o): return _get(self) == _raw(o)
    def __ne__(self, o): return _get(self) != _raw(o)
    def __lt__(self, o): return _get(self) < _raw(o)
    def __le__(self, o): return _get(self) <= _raw(o)
    def __gt__(self, o): return _get(self) > _raw(o)
    def __ge__(self, o): return _get(self) >= _raw(o)
    def __add__(self, o): return _get(self) + _raw(o)
    def __radd__(self, o): return o + _get(self)
    def __sub__(self, o): return _get(self) - _raw(o)
    def __rsub__(self, o): return o - _get(self)
    def __mul__(self, o): return _get(self) * _raw(o)
    def __rmul__(self, o): return o * _get(self)
    def __truediv__(self, o): return _get(self) / _raw(o)
    def __rtruediv__(self, o): return o / _get(self)
    def __floordiv__(self, o): return _get(self) // _raw(o)
    def __rfloordiv__(self, o): return o // _get(self)
    def __mod__(self, o): return _get(self) % _raw(o)
    def __rmod__(self, o): return o % _get(self)
    def __pow__(self, o): return _get(self) ** _raw(o)
    def __rpow__(self, o): return o ** _get(self)
    def __lshift__(self, o): return _get(self) << _raw(o)
    def __rlshift__(self, o): return o << _get(self)
    def __rshift__(self, o): return _get(self) >> _raw(o)
    def __rrshift__(self, o): return o >> _get(self)
    def __and__(self, o): return _get(self) & _raw(o)
    def __rand__(self, o): return o & _get(self)
    def __or__(self, o): return _get(self) | _raw(o)
    def __ror__(self, o): return o | _get(self)
    def __xor__(self, o): return _get(self) ^ _raw(o)
    def __rxor__(self, o): return o ^ _get(self)
    def __matmul__(self, o): return _get(self) @ _raw(o)
    def __rmatmul__(self, o): return o @ _get(self)

    def __iadd__(self, o):
        x = _get(self)
        x += _raw(o)
        return x

    def __isub__(self, o):
        x = _get(self)
        x -= _raw(o)
        return x

    def __imul__(self, o):
        x = _get(self)
        x *= _raw(o)
        return x

    def __itruediv__(self, o):
        x = _get(self)
        x /= _raw(o)
        return x

    def __ifloordiv__(self, o):
        x = _get(self)
        x //= _raw(o)
        return x

    def __imod__(self, o):
        x = _get(self)
        x %= _raw(o)
        return x

    def __ipow__(self, o):
        x = _get(self)
        x **= _raw(o)
        return x

    def __ilshift__(self, o):
        x = _get(self)
        x <<= _raw(o)
        return x

    def __irshift__(self, o):
        x = _get(self)
        x >>= _raw(o)
        return x

    def __iand__(self, o):
        x = _get(self)
        x &= _raw(o)
        return x

    def __ior__(self, o):
        x = _get(self)
        x |= _raw(o)
        return x

    def __ixor__(self, o):
        x = _get(self)
        x ^= _raw(o)
        return x

    def __imatmul__(self, o):
        x = _get(self)
        x @= _raw(o)
        return x


class CallableProxyType(ProxyType):
    def __call__(self, *args, **kw): return _get(self)(*args, **kw)


ProxyType.__name__, CallableProxyType.__name__ = "ProxyType", "CallableProxyType"
for _c in (ReferenceType, ProxyType, CallableProxyType):
    _c.__module__ = "weakref"


def proxy(o, callback=None, /):
    cls = CallableProxyType if callable(o) else ProxyType
    if callback is None and (p := _viper.weak_same(o, cls)) is not None:
        return p
    return cls(o, callback)



def getweakrefcount(o, /): return _viper.weak_count(o)
def getweakrefs(o, /): return _viper.weak_list(o)


def _remove_dead_weakref(d, key, /):
    r = d.get(key)
    if r is not None and r() is None:
        del d[key]
