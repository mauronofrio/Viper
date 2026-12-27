import collections.abc as _abc
class OrderedDict(dict):
    def move_to_end(self, key, last=True):
        v = self.pop(key)
        if last:
            self[key] = v
        else:
            items = list(self.items())
            self.clear()
            self[key] = v
            for k, x in items:
                self[k] = x

    def popitem(self, last=True):
        if not self:
            raise KeyError("dictionary is empty")
        k = next(reversed(self)) if last else next(iter(self))
        return k, self.pop(k)

    def copy(self):
        return OrderedDict(self)

    def __repr__(self):
        return "OrderedDict(" + (dict.__repr__(self) if self else "") + ")"


class defaultdict(dict):
    def __init__(self, default_factory=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.default_factory = default_factory

    def __missing__(self, key):
        if self.default_factory is None:
            raise KeyError(key)
        v = self.default_factory()
        self[key] = v
        return v

    def copy(self):
        return defaultdict(self.default_factory, self)

    def __repr__(self):
        return f"defaultdict({self.default_factory!r}, {dict.__repr__(self)})"


class Counter(dict):
    def __init__(self, iterable=None, **kwds):
        super().__init__()
        self.update(iterable, **kwds)

    def __missing__(self, key):
        return 0

    def update(self, iterable=None, **kwds):
        if iterable is not None:
            if isinstance(iterable, dict):
                for k, n in iterable.items():
                    self[k] = self.get(k, 0) + n
            else:
                for x in iterable:
                    self[x] = self.get(x, 0) + 1
        for k, n in kwds.items():
            self[k] = self.get(k, 0) + n

    def subtract(self, iterable=None, **kwds):
        if iterable is not None:
            if isinstance(iterable, dict):
                for k, n in iterable.items():
                    self[k] = self.get(k, 0) - n
            else:
                for x in iterable:
                    self[x] = self.get(x, 0) - 1
        for k, n in kwds.items():
            self[k] = self.get(k, 0) - n

    def most_common(self, n=None):
        r = sorted(self.items(), key=lambda p: p[1], reverse=True)
        return r if n is None else r[:n]

    def elements(self):
        for k, n in self.items():
            for _ in range(n):
                yield k

    def total(self):
        return sum(self.values())

    def copy(self):
        return Counter(self)

    def __delitem__(self, k):
        if k in self:
            dict.__delitem__(self, k)

    def _keep(self, pairs):
        r = Counter()
        for k, n in pairs:
            if n > 0:
                r[k] = n
        return r

    def __add__(self, o):
        return self._keep([(k, n + o[k]) for k, n in self.items()] + [(k, n) for k, n in o.items() if k not in self])

    def __sub__(self, o):
        return self._keep([(k, n - o[k]) for k, n in self.items()] + [(k, -n) for k, n in o.items() if k not in self])

    def __or__(self, o):
        return self._keep([(k, max(n, o[k])) for k, n in self.items()] + [(k, n) for k, n in o.items() if k not in self])

    def __and__(self, o):
        return self._keep([(k, min(n, o[k])) for k, n in self.items()])

    def __eq__(self, o):
        if not isinstance(o, Counter):
            return dict.__eq__(self, o)
        return all(self[k] == o[k] for c in (self, o) for k in c)

    def __repr__(self):
        if not self:
            return "Counter()"
        return "Counter({" + ", ".join(f"{k!r}: {n!r}" for k, n in self.most_common()) + "})"


class deque:
    """Ring over a list: both ends are amortised O(1)."""

    def __init__(self, iterable=(), maxlen=None):
        if maxlen is not None and maxlen < 0:
            raise ValueError("maxlen must be non-negative")
        self.maxlen = maxlen
        self._d = []
        self._h = 0
        self.extend(iterable)

    def append(self, x):
        if self.maxlen is not None and len(self) >= self.maxlen:
            if not self.maxlen:
                return
            self.popleft()
        self._d.append(x)

    def appendleft(self, x):
        if self.maxlen is not None and len(self) >= self.maxlen:
            if not self.maxlen:
                return
            self.pop()
        if self._h == 0:
            pad = len(self._d) + 8
            self._d[0:0] = [None] * pad
            self._h = pad
        self._h -= 1
        self._d[self._h] = x

    def extend(self, it):
        for x in (list(it) if it is self else it):
            self.append(x)

    def extendleft(self, it):
        for x in (list(it) if it is self else it):
            self.appendleft(x)

    def pop(self):
        if len(self._d) == self._h:
            raise IndexError("pop from an empty deque")
        return self._d.pop()

    def popleft(self):
        h = self._h
        d = self._d
        if len(d) == h:
            raise IndexError("pop from an empty deque")
        x = d[h]
        d[h] = None
        self._h = h = h + 1
        if h > 32 and h * 2 > len(d):
            del d[:h]
            self._h = 0
        return x

    def clear(self):
        self._d = []
        self._h = 0

    def copy(self):
        return deque(self, self.maxlen)

    def rotate(self, n=1):
        k = len(self)
        if k:
            n %= k
            items = self._d[self._h:]
            self._d = items[k - n:] + items[:k - n]
            self._h = 0

    def reverse(self):
        self._d = self._d[self._h:][::-1]
        self._h = 0

    def count(self, x):
        return self._d[self._h:].count(x)

    def index(self, x, *a):
        try:
            return self._d[self._h:].index(x, *a)
        except ValueError:
            raise ValueError(f"{x!r} is not in deque") from None

    def remove(self, x):
        for i, y in enumerate(self):
            if y == x:
                del self._d[self._h + i]
                return
        raise ValueError("deque.remove(x): x not in deque")

    def insert(self, i, x):
        if self.maxlen is not None and len(self) >= self.maxlen:
            raise IndexError("deque already at its maximum size")
        items = self._d[self._h:]
        items.insert(i, x)
        self._d = items
        self._h = 0

    def _at(self, i):
        n = len(self._d) - self._h
        if i < 0:
            i += n
        if not 0 <= i < n:
            raise IndexError("deque index out of range")
        return self._h + i

    def __getitem__(self, i):
        return self._d[self._at(i)]

    def __setitem__(self, i, v):
        self._d[self._at(i)] = v

    def __delitem__(self, i):
        del self._d[self._at(i)]

    def __len__(self):
        return len(self._d) - self._h

    def __iter__(self):
        n = len(self)
        for i in range(n):
            if len(self) != n:
                raise RuntimeError("deque mutated during iteration")
            yield self._d[self._h + i]

    def __reversed__(self):
        return reversed(self._d[self._h:])

    def __contains__(self, x):
        return x in self._d[self._h:]

    def __eq__(self, o):
        return isinstance(o, deque) and list(self) == list(o)

    def __lt__(self, o):
        return list(self) < list(o)

    def __add__(self, o):
        r = self.copy()
        r.extend(o)
        return r

    def __iadd__(self, o):
        self.extend(o)
        return self

    def __mul__(self, n):
        return deque(list(self) * n, self.maxlen)

    def __repr__(self):
        return f"deque({list(self)!r}" + ("" if self.maxlen is None else f", maxlen={self.maxlen}") + ")"


class ChainMap(dict):
    def __init__(self, *maps):
        super().__init__()
        self.maps = list(maps) or [{}]

    def __getitem__(self, k):
        for m in self.maps:
            if k in m:
                return m[k]
        raise KeyError(k)

    def get(self, k, d=None):
        return self[k] if k in self else d

    def __contains__(self, k):
        return any(k in m for m in self.maps)

    def __setitem__(self, k, v):
        self.maps[0][k] = v

    def __iter__(self):
        d = {}
        for m in reversed(self.maps):
            d.update(dict.fromkeys(m))
        return iter(d)

    def keys(self):
        return list(self)

    def values(self):
        return [self[k] for k in self]

    def items(self):
        return [(k, self[k]) for k in self]

    def __len__(self):
        return len(list(iter(self)))

    def new_child(self, m=None):
        return ChainMap({} if m is None else m, *self.maps)


def _field(i):
    return property(lambda self: tuple.__getitem__(self, i))


def _setup_namedtuple(cls, fields, defaults):
    name = cls.__name__
    base_new = tuple.__new__

    def __new__(cls, *args, **kw):
        vals = list(args)
        if len(vals) > len(fields):
            raise TypeError(f"{name}.__new__() takes {len(fields) + 1} positional arguments but {len(vals) + 1} were given")
        for f in fields[len(vals):]:
            if f in kw:
                vals.append(kw.pop(f))
            elif f in defaults:
                vals.append(defaults[f])
            else:
                missing = [g for g in fields[len(args):] if g not in kw and g not in defaults]
                raise TypeError(f"{name}.__new__() missing {len(missing) or 1} required positional argument"
                                f"{'s' if len(missing) > 1 else ''}: " + " and ".join(repr(g) for g in (missing or [f])))
        if kw:
            raise TypeError(f"{name}.__new__() got an unexpected keyword argument {next(iter(kw))!r}")
        return base_new(cls, vals)

    def _make(c, it):
        vals = list(it)
        if len(vals) != len(fields):
            raise TypeError(f"Expected {len(fields)} arguments, got {len(vals)}")
        return base_new(c, vals)

    def _asdict(self):
        return dict(zip(fields, tuple(self)))

    def _replace(self, **kw):
        d = _asdict(self)
        bad = [k for k in kw if k not in d]
        if bad:
            raise TypeError(f"Got unexpected field names: {bad!r}")
        d.update(kw)
        return base_new(type(self), list(d.values()))

    def __repr__(self):
        return type(self).__name__ + "(" + ", ".join(f"{f}={v!r}" for f, v in zip(fields, tuple(self))) + ")"

    def __setattr__(self, k, v):
        if k in fields:
            raise AttributeError("can't set attribute")
        object.__setattr__(self, k, v)
    own = cls.__dict__
    cls.__new__ = staticmethod(__new__)
    cls._make = classmethod(_make)
    cls._asdict = _asdict
    cls._replace = _replace
    cls._fields = tuple(fields)
    cls.__match_args__ = tuple(fields)
    cls._field_defaults = dict(defaults)
    cls.__setattr__ = __setattr__
    if "__repr__" not in own:
        cls.__repr__ = __repr__
    for i, f in enumerate(fields):
        setattr(cls, f, _field(i))


def namedtuple(typename, field_names, *, rename=False, defaults=None, module=None):
    if isinstance(field_names, str):
        field_names = field_names.replace(",", " ").split()
    fields = list(field_names)
    cls = type(typename, (tuple,), {})
    d = list(defaults or ())
    _setup_namedtuple(cls, fields, dict(zip(fields[len(fields) - len(d):], d)) if d else {})
    return cls


class UserDict(_abc.MutableMapping):
    def __init__(self, dict=None, /, **kwargs):
        self.data = {}
        if dict is not None:
            self.update(dict)
        if kwargs:
            self.update(kwargs)

    def __len__(self): return len(self.data)

    def __getitem__(self, key):
        if key in self.data:
            return self.data[key]
        if hasattr(self.__class__, "__missing__"):
            return self.__class__.__missing__(self, key)
        raise KeyError(key)

    def __setitem__(self, key, item): self.data[key] = item
    def __delitem__(self, key): del self.data[key]
    def __iter__(self): return iter(self.data)
    def __contains__(self, key): return key in self.data
    def get(self, key, default=None): return self[key] if key in self else default
    def __repr__(self): return repr(self.data)

    def copy(self):
        c = self.__class__()
        c.data = self.data.copy()
        return c

    @classmethod
    def fromkeys(cls, iterable, value=None):
        d = cls()
        for key in iterable:
            d[key] = value
        return d


class UserList(_abc.MutableSequence):
    def __init__(self, initlist=None):
        self.data = [] if initlist is None else list(initlist)

    def _d(self, o): return o.data if isinstance(o, UserList) else o
    def __repr__(self): return repr(self.data)
    def __lt__(self, o): return self.data < self._d(o)
    def __le__(self, o): return self.data <= self._d(o)
    def __eq__(self, o): return self.data == self._d(o)
    def __gt__(self, o): return self.data > self._d(o)
    def __ge__(self, o): return self.data >= self._d(o)
    def __contains__(self, item): return item in self.data
    def __iter__(self): return iter(self.data)
    def __len__(self): return len(self.data)
    def __getitem__(self, i): return self.__class__(self.data[i]) if isinstance(i, slice) else self.data[i]
    def __setitem__(self, i, item): self.data[i] = item
    def __delitem__(self, i): del self.data[i]
    def __add__(self, o): return self.__class__(self.data + list(self._d(o)))
    def __radd__(self, o): return self.__class__(list(self._d(o)) + self.data)
    def __mul__(self, n): return self.__class__(self.data * n)
    __rmul__ = __mul__
    def append(self, item): self.data.append(item)
    def insert(self, i, item): self.data.insert(i, item)
    def pop(self, i=-1): return self.data.pop(i)
    def remove(self, item): self.data.remove(item)
    def clear(self): self.data.clear()
    def copy(self): return self.__class__(self)
    def count(self, item): return self.data.count(item)
    def index(self, item, *args): return self.data.index(item, *args)
    def reverse(self): self.data.reverse()
    def sort(self, /, *args, **kwds): self.data.sort(*args, **kwds)
    def extend(self, other): self.data.extend(self._d(other))


class UserString(str):
    @property
    def data(self): return str(self)
