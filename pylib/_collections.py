"""What collections takes from C. deque and the constructor of named tuples are in the runtime."""
from _viper import od_move as _od_move, od_view as _od_view, od_popitem as _od_popitem, deque, nt_new as _nt_new, tuplegetter as _tuplegetter, showing as _showing


class defaultdict(dict):
    __slots__ = "default_factory",

    def __init__(self, default_factory=None, /, *args, **kwargs):
        if default_factory is not None and not callable(default_factory):
            raise TypeError("first argument must be callable or None")
        dict.__init__(self, *args, **kwargs)
        self.default_factory = default_factory

    def __missing__(self, key):
        f = self.default_factory
        if f is None:
            raise KeyError(key)
        v = self[key] = f()
        return v

    def copy(self): return type(self)(self.default_factory, self)
    __copy__ = copy

    def __reduce__(self):
        return type(self), () if self.default_factory is None else (self.default_factory,), None, None, iter(self.items())

    def __repr__(self): return f"{type(self).__name__}({_factory(self, self.default_factory)}, {dict.__repr__(self)})"
    __str__ = __repr__

    def __or__(self, other):
        if not isinstance(other, dict):
            return NotImplemented
        new = self.copy()
        new.update(other)
        return new

    def __ior__(self, other):
        self.update(other)
        return self

    def __ror__(self, other):
        if not isinstance(other, dict):
            return NotImplemented
        new = type(self)(self.default_factory, other)
        new.update(self)
        return new


def _factory(self, f):
    "The text of the factory; one that shows the dictionary itself is not followed again."
    return "..." if f is not None and _showing(self) and getattr(f, "__self__", None) is self else repr(f)


def _od_update(self, other, kwds):
    if type(self) is OrderedDict or type(self).__setitem__ is dict.__setitem__:
        dict.update(self, other, **kwds)
        return
    if isinstance(other, dict) or hasattr(other, "keys"):
        for k in list(other.keys()):
            self[k] = other[k]
    else:
        for k, v in other:
            self[k] = v
    for k, v in kwds.items():
        self[k] = v


_missing = object()


class OrderedDict(dict):
    def __init__(self, other=(), /, **kwds):
        _od_update(self, other, kwds)

    def update(self, other=(), /, **kwds):
        _od_update(self, other, kwds)

    def keys(self, /): return _od_view(self, 0)
    def values(self, /): return _od_view(self, 1)
    def items(self, /): return _od_view(self, 2)

    def pop(self, key, default=_missing):
        "Remove the key and return its value, the default if the key is not there."
        hash(key)
        return dict.pop(self, key) if default is _missing else dict.pop(self, key, default)

    def move_to_end(self, key, last=True):
        "Move an existing element to the end (or beginning if last is false)."
        _od_move(self, key, last)

    def popitem(self, last=True):
        "Remove and return a (key, value) pair, the last one or the first one."
        if type(self) is OrderedDict:
            return _od_popitem(self, last)
        if not self:
            raise KeyError("dictionary is empty")
        k = next(reversed(self) if last else iter(self))
        return k, self.pop(k)

    def __eq__(self, other):
        if isinstance(other, OrderedDict):
            return dict.__eq__(self, other) and all(map(_same, self, other))
        return dict.__eq__(self, other)

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def copy(self): return self.__class__(self)

    @classmethod
    def fromkeys(cls, iterable, value=None):
        self = cls()
        for key in iterable:
            self[key] = value
        return self

    def __reduce__(self):
        state = self.__getstate__()
        return self.__class__, (), state, None, iter(self.items())

    def __repr__(self):
        if _showing(self):
            return "..."
        return f"{self.__class__.__name__}({dict(self.items())!r})" if self else f"{self.__class__.__name__}()"

    __str__ = __repr__

    def __ior__(self, other):
        self.update(other)
        return self

    def __or__(self, other):
        if not isinstance(other, dict):
            return NotImplemented
        new = self.__class__(self)
        new.update(other)
        return new

    def __ror__(self, other):
        if not isinstance(other, dict):
            return NotImplemented
        new = self.__class__(other)
        new.update(self)
        return new


def _same(a, b): return a is b or a == b


def _count_elements(mapping, iterable):
    "Tally elements from the iterable."
    get = mapping.get
    for elem in iterable:
        mapping[elem] = get(elem, 0) + 1


for _c in (defaultdict, OrderedDict):
    _c.__module__ = "collections"
