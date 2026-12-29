# Docstrings that dataclasses write, repr() and str() that call each other for ever, __complex__ of subclasses.
import dataclasses, inspect, collections, typing
@dataclasses.dataclass
class A: pass
@dataclasses.dataclass
class B:
    x: int
    y: list[int] = dataclasses.field(default_factory=list)
    z: typing.Optional[str] = None
    def m(self): pass
@dataclasses.dataclass(frozen=True, order=True)
class C:
    """own"""
    x: int = 3
D = dataclasses.make_dataclass("D", ["a", ("b", int), ("c", int, 5)])
for k in (A, B, C, D): print(k.__doc__)
class R:
    pass
R.__repr__ = R.__str__
for f in (repr, str, ascii, format, lambda x: f"{x}", lambda x: "%s" % x):
    try: f(R())
    except RecursionError as e: print("RecursionError")
class Q:
    def __repr__(self): return str(self)
for f in (repr, str, ascii, format, lambda x: f"{x!r}", lambda x: "%s" % x):
    try: f(Q())
    except RecursionError as e: print("RecursionError")
class F:
    def __format__(self, s): return format(self, s)
try: f"{F()}"
except RecursionError as e: print("RecursionError")

@dataclasses.dataclass
class G:
    a: "int"
    b: A = dataclasses.field(default=None, kw_only=True)
    c: collections.deque = dataclasses.field(default_factory=collections.deque)
    d: typing.Union[int, None] = 1
    e: int | None = None
    f: typing.List[int] = dataclasses.field(default=None, init=False)
    h: typing.ClassVar[int] = 4
    i: dataclasses.InitVar[int] = 2
    j: typing.Callable[[int], str] = len
    k: typing.Any = "x"
@dataclasses.dataclass(init=False)
class H: x: int
@dataclasses.dataclass
class J(B): w: float = 1.5
for k in (G, H, J): print(k.__doc__)
class K(complex):
    def __complex__(self): return 42j
class L(complex):
    def __complex__(self): return None
class M(complex):
    def __complex__(self): return self
print(complex(K(1)), complex(K(1), 2), complex(1, K(3)), K(1) + 0)
try: complex(L(1))
except TypeError as e: print(e)
import warnings
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); print(complex(M(2)), type(complex(M(2))).__name__, w[0].category.__name__, str(w[0].message))
