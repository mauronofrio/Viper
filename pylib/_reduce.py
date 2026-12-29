"""object.__reduce_ex__ and object.__getstate__, for pickle and copy. The runtime calls these for every kind of value."""
import builtins
import copyreg
import _viper
from _viper import iter_reduce, set_reduce

_BUILTIN = {range: lambda o: (range, (o.start, o.stop, o.step)), slice: lambda o: (slice, (o.start, o.stop, o.step)),
            bytearray: lambda o: (bytearray, (bytes(o),))}
_DESCRIPTORS = type(str.upper), type(int.__add__)


def _newargs(o):
    t = type(o)
    f = getattr(t, "__getnewargs_ex__", None)
    if f is not None:
        r = f(o)
        if not isinstance(r, tuple):
            raise TypeError(f"__getnewargs_ex__ should return a tuple, not '{type(r).__name__}'")
        if len(r) != 2:
            raise ValueError(f"__getnewargs_ex__ should return a tuple of length 2, not {len(r)}")
        if not isinstance(r[0], tuple):
            raise TypeError(f"first item of the tuple returned by __getnewargs_ex__ must be a tuple, not '{type(r[0]).__name__}'")
        if not isinstance(r[1], dict):
            raise TypeError(f"second item of the tuple returned by __getnewargs_ex__ must be a dict, not '{type(r[1]).__name__}'")
        return r
    f = getattr(t, "__getnewargs__", None)
    if f is not None:
        r = f(o)
        if not isinstance(r, tuple):
            raise TypeError(f"__getnewargs__ should return a tuple, not '{type(r).__name__}'")
        return r, None
    return None, None


def getstate(o):
    """The state as object.__getstate__ gives it."""
    state = getattr(o, "__dict__", None)
    names = copyreg._slotnames(type(o)) if not isinstance(o, type) else []
    state = {k: v for k, v in state.items() if k not in names} or None if state else None
    slots = {n: getattr(o, n) for n in names if hasattr(o, n)}
    return (state, slots) if slots else state


def _state(o):
    f = type(o).__getstate__
    return getstate(o) if f is object.__getstate__ else f(o)


def reduce(o, proto, plain):
    """plain: an instance of a class, or a value of a builtin type that the runtime knows how to rebuild."""
    if type(o) in _DESCRIPTORS:
        return getattr, (o.__objclass__, o.__name__)
    t = type(o)
    if t in _BUILTIN:
        return _BUILTIN[t](o)
    again = iter_reduce(o)
    if again is not None:
        return again
    if isinstance(o, BaseException):
        args = o.args
        if isinstance(o, OSError) and len(args) == 2 and o.filename is not None:
            args = (*args, o.filename) if o.filename2 is None else (*args, o.filename, None, o.filename2)
        state = dict(getattr(o, "__dict__", None) or {})
        if isinstance(o, ImportError):
            state.update({n: v for n in ("name", "path", "name_from") if (v := getattr(o, n)) is not None})
        elif isinstance(o, AttributeError):
            state.update({"args": args} if o.name is None else {"name": o.name, "args": args})
        return (t, args, state) if state else (t, args)
    if isinstance(o, (set, frozenset)):
        return t, (list(o),), _state(o)
    if isinstance(o, bytearray):
        return t, (bytes(o),), _state(o)
    if not plain or t.__name__ == "mappingproxy" and t.__module__ == "builtins":
        raise TypeError(f"cannot pickle '{t.__name__}' object")
    if proto < 2:
        return copyreg._reduce_ex(o, proto)
    args, kwargs = _newargs(o)
    state = _state(o)
    items = iter(o) if isinstance(o, list) else None
    pairs = iter(o.items()) if isinstance(o, dict) else None
    if kwargs:
        return copyreg.__newobj_ex__, (t, args, kwargs), state, items, pairs
    return copyreg.__newobj__, (t, *(args or ())), state, items, pairs


set_reduce(reduce, getstate)
