import _viper
from collections.abc import MutableMapping


class ref:
    def __init__(self, o, callback=None):
        self._w = _viper.weak_new(o, None if callback is None else (lambda: callback(self)))
        self._h = None

    def __call__(self):
        return _viper.weak_get(self._w)

    def __eq__(self, o):
        if not isinstance(o, ref):
            return NotImplemented
        a, b = self(), o()
        return self is o if a is None or b is None else a == b

    def __hash__(self):
        if self._h is None:
            o = self()
            if o is None:
                raise TypeError("weak object has gone away")
            self._h = hash(o)
        return self._h


ReferenceType = ref


class WeakMethod(ref):
    def __init__(self, m, callback=None):
        super().__init__(m.__self__, callback)
        self._f = m.__func__

    def __call__(self):
        o = _viper.weak_get(self._w)
        return None if o is None else getattr(o, self._f.__name__)


class _Proxy:
    def __init__(self, o):
        self.__dict__["_r"] = ref(o)

    def __getattr__(self, n):
        o = self.__dict__["_r"]()
        if o is None:
            raise ReferenceError("weakly-referenced object no longer exists")
        return getattr(o, n)

    def __setattr__(self, n, v):
        setattr(self.__dict__["_r"](), n, v)


def proxy(o, callback=None):
    return _Proxy(o)


class finalize:
    def __init__(self, o, f, /, *a, **k):
        self._c = (f, a, k)
        self._w = _viper.weak_new(o, self)

    def __call__(self, _=None):
        c, self._c = self._c, None
        if c is not None:
            return c[0](*c[1], **c[2])

    @property
    def alive(self):
        return self._c is not None

    def detach(self):
        self._c = None


class WeakValueDictionary(MutableMapping):
    def __init__(self, other=(), /, **kw):
        self._d = {}
        self.update(other, **kw)

    def _live(self):
        return [(k, v) for k, v in [(k, r()) for k, r in list(self._d.items())] if v is not None]

    def __getitem__(self, k):
        v = self._d[k]()
        if v is None:
            raise KeyError(k)
        return v

    def __setitem__(self, k, v):
        d = self._d
        r = ref(v, lambda x: d.pop(k) if d.get(k) is x else None)
        d[k] = r

    def __delitem__(self, k):
        del self._d[k]

    def __iter__(self):
        return iter([k for k, _ in self._live()])

    def __len__(self):
        return len(self._live())


class WeakKeyDictionary(MutableMapping):
    def __init__(self, other=(), /, **kw):
        self._d = {}
        self.update(other)

    def _live(self):
        return [k for k in [r() for r in list(self._d)] if k is not None]

    def __getitem__(self, k):
        return self._d[ref(k)]

    def __setitem__(self, k, v):
        d = self._d
        r = ref(k, lambda x: d.pop(x, None))
        hash(r)
        d[r] = v

    def __delitem__(self, k):
        del self._d[ref(k)]

    def __iter__(self):
        return iter(self._live())

    def __len__(self):
        return len(self._live())


class WeakSet:
    def __init__(self, it=()):
        self._d = WeakKeyDictionary()
        for x in it:
            self.add(x)

    def add(self, x): self._d[x] = True
    def discard(self, x): self._d.pop(x, None)
    def remove(self, x): del self._d[x]
    def __contains__(self, x): return x in self._d
    def __iter__(self): return iter(self._d)
    def __len__(self): return len(self._d)
