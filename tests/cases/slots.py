A = type("A", (tuple,), {"__slots__": ()})
class B(tuple): __slots__ = ()
class C: __slots__ = ("a",)
D = type("D", (), {"__slots__": ("a",)})
for x in (A(), B(), C(), D()):
    try: x.new = 1; print("set")
    except AttributeError as e: print(e)
    try: x.a = 1; print("set")
    except AttributeError as e: print(e)
    print(hasattr(x, "__dict__"))
print(hasattr(iter([]), "send"), hasattr((x for x in []), "send"))
import copy, dataclasses
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
class Base: __slots__ = ("x", "__priv")
class Sub(Base):
    __slots__ = "y"
    z = 5
    def __init__(self): self.x, self.y = 1, 2
    def m(self): pass
class Loose(Base):
    def __init__(self): self.x = 1; self.w = 2
class WithDict: __slots__ = ("a", "__dict__")
class L(list): __slots__ = ("tag",)
s = Sub(); print(s.x, s.y, s.z, hasattr(s, "__dict__"), Sub.__slots__, copy.copy(s).y, copy.deepcopy(s).x)
t(lambda: setattr(s, "q", 1)); t(lambda: setattr(s, "z", 1)); t(lambda: setattr(s, "m", 1)); t(lambda: object.__setattr__(s, "q", 1)); t(lambda: vars(s)); t(lambda: s.__dict__)
del s.x; t(lambda: s.x); s.x = 9; print(s.x)
l = Loose(); l.new = 3; print(l.w, l.x, l.new, hasattr(l, "__dict__")); w = WithDict(); w.a = 1; w.b = 2; print(w.a, w.b); q = L([1]); q.tag = "t"; print(q, q.tag); t(lambda: setattr(q, "nope", 1))
@dataclasses.dataclass(slots=True)
class DS:
    a: int
    b: int = 3
d = DS(1); print(d, DS.__slots__); t(lambda: setattr(d, "c", 1)); d.b = 7; print(d, d == DS(1, 7), dataclasses.replace(d, a=2), copy.copy(d))
@dataclasses.dataclass(frozen=True, slots=True)
class DF: a: int
t(lambda: setattr(DF(1), "a", 2)); print(DF(1), hash(DF(1)) == hash(DF(1)))
def bad():
    class X:
        __slots__ = ("a",)
        a = 1
t(bad); t(lambda: type("Y", (), {"__slots__": ("1a",)})); t(lambda: type("Y", (), {"__slots__": (1,)}))
