import dataclasses, copy, inspect, typing
from dataclasses import dataclass, field, InitVar, KW_ONLY, fields, asdict, astuple, replace, make_dataclass, is_dataclass
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
@dataclass
class A:
    x: int
    y: float = 2.5
    z: list = field(default_factory=list)
    c: typing.ClassVar[int] = 7
    h: str = field(default="h", repr=False, compare=False)
    n: int = field(init=False, default=4)
print(A(1), A(1) == A(1), A(1, h="k") == A(1), A(1) == A(2), A(1).h, A.c, A(1).n, A(x=3, z=[1]), A.__match_args__, [f.name for f in fields(A)])
for f in (lambda: A(), lambda: A(1, 2, 3, 4, 5), lambda: A(1, q=2), lambda: A(1, x=2), lambda: A(1) < A(2), lambda: hash(A(1)), lambda: asdict(A(1, z=[A(2)])), lambda: astuple(A(1, z=[A(2)])), lambda: replace(A(1), x=9), lambda: replace(A(1), n=9), lambda: copy.replace(A(1), x=8), lambda: is_dataclass(A), lambda: is_dataclass(A(1)), lambda: is_dataclass(5), lambda: fields(5), lambda: asdict(A), lambda: replace(A, x=1), lambda: A(1).__eq__(5)): t(f)
@dataclass(order=True, frozen=True)
class V:
    major: int
    minor: int = 0
    tag: str = field(default="", compare=False)
print(V(1) < V(1, 1), V(1, 2) >= V(1, 2, "x"), sorted([V(2), V(1, 5), V(1)]), max(V(1), V(3)), {V(1): 2}[V(1)], hash(V(1)) == hash(V(1, 0, "z")), hash(V(1, 2)) == hash((1, 2)))
v = V(1)
for f in (lambda: setattr(v, "major", 2), lambda: setattr(v, "other", 2), lambda: delattr(v, "major"), lambda: V(1) < 5, lambda: V("a") < V(1)): t(f)
@dataclass
class B(A):
    w: int = 5
    x: str = "over"
    db: InitVar[int] = None
    _: KW_ONLY
    k: int = 1
    r: int
    def __post_init__(self, db): self.sum = self.w + (db or 0)
print(B(r=1), B(r=2, db=10).sum, B.__match_args__); t(lambda: B()); t(lambda: B(1, 2, 3, 4, 5, 6, 7)); t(lambda: replace(B(r=1), w=1).sum)
print(inspect.signature(A), inspect.signature(V), A.__init__.__qualname__, A.__eq__.__name__)
@dataclass(eq=False)
class I: a: int
print(I(1) == I(1), hash(I(1)) != None); i = I(1); print(i == i)
@dataclass(unsafe_hash=True)
class U: a: int; b: list = field(default_factory=list, hash=False)
print(hash(U(1)) == hash((1,)))
@dataclass(repr=False, init=False)
class M:
    a: int = 1
    def __init__(self, z): self.a = z
    def __repr__(self): return "custom"
print(M(5), M(5).a)
@dataclass
class R:
    kids: list = field(default_factory=list)
r = R(); r.kids.append(r); print(r)
class Mk(type): pass
def e1():
    @dataclass
    class X: a: list = []
def e2():
    @dataclass
    class X:
        a: int = 1
        b: int
def e3():
    @dataclass(order=True, eq=False)
    class X: a: int
def e4():
    @dataclass
    class X(V): q: int = 1
def e5():
    @dataclass(frozen=True)
    class X(A): q: int = 1
def e6():
    @dataclass(order=True)
    class X:
        a: int
        def __lt__(self, o): return True
def e7():
    @dataclass(unsafe_hash=True)
    class X:
        a: int
        def __hash__(self): return 1
def e8():
    @dataclass
    class X: a = field(default=1)
def e9():
    @dataclass(weakref_slot=True)
    class X: a: int
def e10(): return field(default=1, default_factory=int)
for f in (e1, e2, e3, e4, e5, e6, e7, e8, e9, e10): t(f)
P = make_dataclass("P", [("x", int), "y", ("z", int, field(default=3))], bases=(), namespace={"add": lambda self: self.x + self.z}); print(P(1, 2), P(1, 2).add(), P.__module__); t(lambda: make_dataclass("Q", ["a", "a"])); t(lambda: make_dataclass("Q", ["class"]))
class Parent:
    def __init__(self): self.p = 1
@dataclass
class Child(Parent):
    a: int
    def __post_init__(self): super().__init__()
print(Child(2), Child(2).p)
@dataclass
class Outer:
    @dataclass
    class In: a: int = 1
    i: In = field(default_factory=In)
print(Outer()); print(A.__dataclass_params__); print(repr(fields(A)[0].name)); print(fields(A)[2].default_factory, fields(A)[0].default is dataclasses.MISSING, fields(A)[0].type)
class Desc:
    def __set_name__(self, o, n): self.n = "_" + n
    def __get__(self, i, o): return 10 if i is None else getattr(i, self.n)
    def __set__(self, i, v): setattr(i, self.n, int(v))
@dataclass
class WD: q: int = Desc()
print(WD().q, WD("5").q, WD(2))
@dataclass
class SA:
    a: int
    def __setattr__(self, k, v): super().__setattr__(k, v * 2)
print(SA(4).a); d = asdict(A(1), dict_factory=lambda p: sorted(p, key=lambda q: q[0])); print(d)
@dataclass
class G(typing.Generic[typing.TypeVar("T")]): v: int
print(G[int](5), G(5) == G(5))
