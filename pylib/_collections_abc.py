import sys
import _viper
from abc import abstractmethod, ABCMeta

__name__ = "collections.abc"


def _check_methods(C, *methods):
    for method in methods:
        for B in C.__mro__:
            if method in B.__dict__:
                if B.__dict__[method] is None:
                    return NotImplemented
                break
        else:
            return NotImplemented
    return True


class _Sample:
    def method(self): pass


async def _co(): pass


_c = _co()
_COROUTINE = type(_c)
_c.close()
_CALLABLE = (type(lambda: 0), type(len), type(_Sample().method), type)


def _has(c, names):
    if c is _COROUTINE:
        return all(n in ("__await__", "send", "throw", "close", "__hash__") for n in names)
    for n in names:
        if n == "__call__":         # every class has it through its metaclass
            if not (issubclass(c, _CALLABLE) or any("__call__" in k.__dict__ for k in c.__mro__)):
                return False
            continue
        if getattr(c, n, None) is None or (n == "__hash__" and c in (list, dict, set, bytearray)):
            return False
    return True


class _Meta(ABCMeta):
    def __instancecheck__(cls, o):
        if _viper.isinst(o, cls):
            return True
        need = cls.__dict__.get("_duck")
        return need is not None and _has(type(o), need) or _viper.abc_check(cls, type(o))

    def __subclasscheck__(cls, c):
        if _viper.issub(c, cls):
            return True
        need = cls.__dict__.get("_duck")
        return need is not None and _has(c, need) or _viper.abc_check(cls, c)


class Hashable(metaclass=_Meta):
    _duck = ("__hash__",)

    @abstractmethod
    def __hash__(self): return 0


class Iterable(metaclass=_Meta):
    _duck = ("__iter__",)

    @abstractmethod
    def __iter__(self):
        while False:
            yield None


class Iterator(Iterable):
    _duck = ("__iter__", "__next__")

    @abstractmethod
    def __next__(self): raise StopIteration

    def __iter__(self): return self


class Reversible(Iterable):
    _duck = ("__reversed__", "__iter__")


class Generator(Iterator):
    _duck = ("__iter__", "__next__", "send", "throw", "close")


class Awaitable(metaclass=_Meta):
    _duck = ("__await__",)


class Coroutine(Awaitable):
    _duck = ("__await__", "send", "throw", "close")


class AsyncIterable(metaclass=_Meta):
    _duck = ("__aiter__",)


class AsyncIterator(AsyncIterable):
    _duck = ("__anext__", "__aiter__")


class AsyncGenerator(AsyncIterator):
    _duck = ("__aiter__", "__anext__", "asend", "athrow", "aclose")


class Sized(metaclass=_Meta):
    _duck = ("__len__",)

    @abstractmethod
    def __len__(self): return 0


class Container(metaclass=_Meta):
    _duck = ("__contains__",)

    @abstractmethod
    def __contains__(self, x): return False


class Collection(Sized, Iterable, Container):
    _duck = ("__len__", "__iter__", "__contains__")


class Callable(metaclass=_Meta):
    _duck = ("__call__",)


class Buffer(metaclass=_Meta):
    _duck = ("__buffer__",)


class Sequence(Reversible, Collection):
    @abstractmethod
    def __getitem__(self, i): raise IndexError

    def __iter__(self):
        i = 0
        try:
            while True:
                yield self[i]
                i += 1
        except IndexError:
            return

    def __contains__(self, value):
        for v in self:
            if v is value or v == value:
                return True
        return False

    def __reversed__(self):
        for i in range(len(self) - 1, -1, -1):
            yield self[i]

    def index(self, value, start=0, stop=None):
        n = len(self)
        if start < 0:
            start = max(n + start, 0)
        if stop is None:
            stop = n
        elif stop < 0:
            stop += n
        for i in range(start, min(stop, n)):
            v = self[i]
            if v is value or v == value:
                return i
        raise ValueError

    def count(self, value):
        return sum([1 for v in self if v is value or v == value])


ByteString = Sequence


class MutableSequence(Sequence):
    @abstractmethod
    def __setitem__(self, i, v): raise IndexError

    @abstractmethod
    def __delitem__(self, i): raise IndexError

    @abstractmethod
    def insert(self, i, v): raise IndexError

    def append(self, v):
        self.insert(len(self), v)

    def clear(self):
        while len(self):
            self.pop()

    def reverse(self):
        n = len(self)
        for i in range(n // 2):
            self[i], self[n - i - 1] = self[n - i - 1], self[i]

    def extend(self, values):
        for v in list(values):
            self.append(v)

    def pop(self, i=-1):
        v = self[i]
        del self[i]
        return v

    def remove(self, v):
        del self[self.index(v)]

    def __iadd__(self, values):
        self.extend(values)
        return self


class Set(Collection):
    @classmethod
    def _from_iterable(cls, it):
        return cls(it)

    def __le__(self, o):
        if not isinstance(o, Set):
            return NotImplemented
        return len(self) <= len(o) and all([e in o for e in self])

    def __lt__(self, o):
        if not isinstance(o, Set):
            return NotImplemented
        return len(self) < len(o) and self.__le__(o)

    def __ge__(self, o):
        if not isinstance(o, Set):
            return NotImplemented
        return len(self) >= len(o) and all([e in self for e in o])

    def __gt__(self, o):
        if not isinstance(o, Set):
            return NotImplemented
        return len(self) > len(o) and self.__ge__(o)

    def __eq__(self, o):
        if not isinstance(o, Set):
            return NotImplemented
        return len(self) == len(o) and self.__le__(o)

    def __and__(self, o):
        if not isinstance(o, Iterable):
            return NotImplemented
        return self._from_iterable([v for v in o if v in self])

    __rand__ = __and__

    def isdisjoint(self, o):
        for v in o:
            if v in self:
                return False
        return True

    def __or__(self, o):
        if not isinstance(o, Iterable):
            return NotImplemented
        return self._from_iterable([e for s in (self, o) for e in s])

    __ror__ = __or__

    def __sub__(self, o):
        if not isinstance(o, Iterable):
            return NotImplemented
        o = list(o)
        return self._from_iterable([v for v in self if v not in o])

    def __xor__(self, o):
        if not isinstance(o, Iterable):
            return NotImplemented
        o = self._from_iterable(o)
        return (self - o) | (o - self)


class MutableSet(Set):
    @abstractmethod
    def add(self, v): raise NotImplementedError

    @abstractmethod
    def discard(self, v): raise NotImplementedError

    def remove(self, v):
        if v not in self:
            raise KeyError(v)
        self.discard(v)

    def pop(self):
        for v in self:
            self.discard(v)
            return v
        raise KeyError

    def clear(self):
        while len(self):
            self.pop()

    def __ior__(self, it):
        for v in it:
            self.add(v)
        return self

    def __iand__(self, it):
        for v in self - it:
            self.discard(v)
        return self

    def __isub__(self, it):
        for v in list(it):
            self.discard(v)
        return self


class Mapping(Collection):
    @abstractmethod
    def __getitem__(self, k): raise KeyError

    def get(self, k, default=None):
        try:
            return self[k]
        except KeyError:
            return default

    def __contains__(self, k):
        try:
            self[k]
        except KeyError:
            return False
        return True

    def keys(self):
        return KeysView(self)

    def items(self):
        return ItemsView(self)

    def values(self):
        return ValuesView(self)

    def __eq__(self, o):
        if not isinstance(o, Mapping):
            return NotImplemented
        return dict(self.items()) == dict(o.items())


class MappingView(Sized):
    def __init__(self, mapping):
        self._mapping = mapping

    def __len__(self):
        return len(self._mapping)

    def __repr__(self):
        return f"{type(self).__name__}({self._mapping!r})"


class KeysView(MappingView, Set):
    @classmethod
    def _from_iterable(cls, it):
        return set(it)

    def __contains__(self, k):
        return k in self._mapping

    def __iter__(self):
        yield from self._mapping


class ItemsView(MappingView, Set):
    @classmethod
    def _from_iterable(cls, it):
        return set(it)

    def __contains__(self, item):
        k, v = item
        try:
            x = self._mapping[k]
        except KeyError:
            return False
        return x is v or x == v

    def __iter__(self):
        for k in self._mapping:
            yield (k, self._mapping[k])


class ValuesView(MappingView, Collection):
    def __contains__(self, value):
        for v in self:
            if v is value or v == value:
                return True
        return False

    def __iter__(self):
        for k in self._mapping:
            yield self._mapping[k]


_marker = object()


class MutableMapping(Mapping):
    @abstractmethod
    def __setitem__(self, k, v): raise KeyError

    @abstractmethod
    def __delitem__(self, k): raise KeyError

    def pop(self, k, default=_marker):
        try:
            v = self[k]
        except KeyError:
            if default is _marker:
                raise
            return default
        del self[k]
        return v

    def popitem(self):
        for k in self:
            v = self[k]
            del self[k]
            return k, v
        raise KeyError

    def clear(self):
        while len(self):
            self.popitem()

    def update(self, other=(), /, **kw):
        if isinstance(other, Mapping) or hasattr(other, "keys"):
            for k in other.keys():
                self[k] = other[k]
        else:
            for k, v in other:
                self[k] = v
        for k, v in kw.items():
            self[k] = v

    def setdefault(self, k, default=None):
        try:
            return self[k]
        except KeyError:
            self[k] = default
        return default


for _t in (tuple, str, range, memoryview, bytes):
    Sequence.register(_t)
for _t in (list, bytearray):
    MutableSequence.register(_t)
if "array" in sys.modules:
    MutableSequence.register(sys.modules["array"].array)
Set.register(frozenset)
MutableSet.register(set)
MutableMapping.register(dict)
KeysView.register(type({}.keys()))
ItemsView.register(type({}.items()))
ValuesView.register(type({}.values()))


_viper.match_abc(Sequence, Mapping)
