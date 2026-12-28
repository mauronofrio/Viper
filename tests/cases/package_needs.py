import copy
import io
import pickle
import typing
from types import GenericAlias, MethodType

# What popular packages were found to rely on.
its = [iter([1, 2, 3]), iter((1, 2, 3)), iter("aé€"), iter(b"abc"), iter(range(5))]
for it in its:
    next(it)
    c = copy.copy(it)
    d = copy.deepcopy(it)
    p = pickle.loads(pickle.dumps(it))
    print(type(it).__name__, list(it), list(c), list(d), list(p), list(copy.copy(it)))


class Color(typing.NamedTuple):
    r: int
    g: int = 0

    @property
    def hex(self): return f"#{self.r:02x}{self.g:02x}"

    def dim(self): return self._replace(r=self.r // 2)


print(Color(255).hex, Color(9, 8).dim(), Color.__annotations__, Color._field_defaults)


class Box:
    __class_getitem__ = classmethod(GenericAlias)
    made = classmethod(dict)

    @classmethod
    def name(cls): return cls.__name__


class Sub(Box): pass


print(Box[int], Box[int, str].__args__, Sub[int].__origin__ is Sub, isinstance(Box.name, MethodType), Sub.name(), Sub.name.__func__ is Box.__dict__["name"].__func__)
print(Box.__dir__(Box())[:0], "name" in object.__dir__(Box()), sorted(x for x in Box().__dir__() if x[0] != "_"))


class D:
    def __dir__(self): return ["z", "a", *super().__dir__()[:0]]


print(dir(D()), property.__set_name__(property(), D, "x"))


class Named(io.TextIOWrapper):
    def __init__(self, stream, name=None, mode=None, **kw):
        super().__init__(stream, **kw)
        self._name, self._mode = name, mode

    @property
    def name(self): return self._name


raw = io.BytesIO(b"one\ntwo\n")
t = Named(raw, name="<in>", mode="r", encoding="utf-8")
print(t.name, t.readline(), t.read(), isinstance(t, io.TextIOWrapper), t.encoding)


class Log(io.BytesIO):
    def __init__(self, *a, tag=None):
        super().__init__(*a)
        self.tag = tag


print(Log(b"x", tag=5).read(), Log(tag=1).tag)


class Raw(io.RawIOBase):
    def __init__(self, data): self.data = data
    def readable(self): return True

    def readinto(self, b):
        n = min(len(b), len(self.data), 3)
        b[:n], self.data = self.data[:n], self.data[n:]
        return n


print(io.BufferedReader(Raw(b"hello world")).read(7), io.TextIOWrapper(io.BufferedReader(Raw(b"a\r\nb"))).readlines())


class Keys:
    def keys(self): return ["a", "b"]
    def __getitem__(self, k): return k * 2


def f(**kw): return kw


print(f(**Keys()), {**Keys()}, dict(**Keys(), c=1))
try:
    f(**5)
except TypeError as e:
    print(str(e)[-30:])

try:
    anext = anext
    aiter = aiter
except NameError:
    print("missing")


async def agen():
    yield 7


async def use():
    print(await anext(agen()), await anext(aiter(agen())))


try:
    use().send(None)
except StopIteration:
    pass


class Aw:
    def __await__(self): return self.impl().__await__()

    async def impl(self):
        await Pause()
        return 5


class Pause:
    def __await__(self): return (yield "paused")


async def run(): return await Aw() + 1


r = run()
w = r.__await__()
print(type(w).__name__, w.send(None), iter(w) is w)
try:
    w.send(None)
except StopIteration as e:
    print(e.value)

import collections
import collections.abc


class Seq(collections.abc.Sequence):
    def __len__(self): return 2
    def __getitem__(self, i): return [10, 20][i]


class Map(collections.abc.Mapping):
    def __len__(self): return 1
    def __iter__(self): return iter(["k"])
    def __getitem__(self, i): return {"k": 9}[i]


def kind(x):
    match x:
        case [a, *b]: return "seq", a, b
        case {"k": v, **rest}: return "map", v, rest
        case {}: return "empty map"
        case _: return "other"


for x in ([1, 2], (1,), collections.deque([3, 4]), range(2), memoryview(b"ab"), Seq(), Map(), {"k": 1, "z": 2}, {}, "ab", b"ab", {1}, collections.UserList([5]), collections.ChainMap({"k": 4}), collections.OrderedDict(k=3), collections.UserDict(k=1), iter([1])):
    print(kind(x))


def fn(a, b=1, *, c=2): return a, b, c


fn.__defaults__ = (5, 6)
fn.__kwdefaults__ = {"c": 7}
print(fn(), fn(1), fn.__defaults__, fn.__kwdefaults__)
fn.__defaults__ = None
try:
    fn()
except TypeError as e:
    print(e)
fn.__qualname__ = "Other.fn"
try:
    fn()
except TypeError as e:
    print(e)


class OnlySet:
    def __set__(self, o, v): o.__dict__["x"] = v * 2


class HasSet:
    x = OnlySet()


h = HasSet()
print(type(h.x).__name__)
h.x = 4
print(h.x)


class Lazy:
    def __getattr__(self, name): raise AttributeError("asked " + name)


import copy
z = Lazy()
z.v = [1]
print(copy.copy(z).v, z.__init__() is None, z.__new__(Lazy).__class__.__name__, hasattr(z, "nope"))


class St:
    @staticmethod
    def s(a: int): "doc"


w = St.__dict__["s"]
print(w.__name__, w.__qualname__, w.__doc__, w.__isabstractmethod__, w.__annotations__)
