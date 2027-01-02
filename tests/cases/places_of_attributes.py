"""The same place in the source meets objects, classes, modules and proxies one after the other, and classes change under it."""
import functools
import types


def get(o): return o.x
def put(o, v): o.x = v
def call(o, *a): return o.m(*a)
def call0(o): return o.m()
def call1(o, a): return o.m(a)


def tried(f, *a):
    try:
        return f(*a)
    except Exception as e:
        return type(e).__name__, str(e)


class C:
    x = "class"
    def __init__(self, own=True):
        self.a = 1
        if own: self.x = "own"


class D(C):
    pass


for o in (C(), C, C(), C(False), C, C()): print(get(o))
print([get(o) for o in (C(), C, C(), C(False), C, C(), D, D(), D(False), C)])


# Values of every kind in the class, hidden or not by the object.
class Free:                                        # an ordinary object: no descriptor
    def __repr__(self): return "<Free>"


class Gives:
    def __get__(self, o, t): return ("gives", o is None, t.__name__)


class Both(Gives):
    def __set__(self, o, v): print("set", v)


def plain(self, *a): return "plain", type(self).__name__, a


for value in (1, None, 2.5, "s", [1], (1,), {1: 2}, {3}, int, C, Free(), Gives(), Both(), plain, len, staticmethod(plain), classmethod(plain), property(lambda self: "prop"), functools.partial(plain, 1), types.SimpleNamespace(a=1), b"b", 1 << 70):
    K = type("K", (), {"x": value, "m": value})
    a, b, c = K(), K(), K()
    b.__dict__["x"] = "hidden"; c.__dict__["x"] = "dict"; c.__dict__["m"] = lambda *a: ("own m", a)
    r = []
    for o in (a, a, b, a, c, b, K, a, K):
        v = tried(get, o)
        r.append(v() if isinstance(v, types.MethodType) else "partial" if isinstance(v, functools.partial) else "property" if isinstance(v, property) else getattr(v, "__name__", v) if callable(v) else v)
    print(type(value).__name__, r)
    print("   ", [v if isinstance(v, tuple) else type(v).__name__ for v in (tried(call0, a), tried(call0, c), tried(call1, a, 5), tried(call, a, 1, 2), tried(call0, a))])


# The class changes while the place remembers it.
class P:
    @property
    def x(self): return "first"
    def m(self): return "m1"


p = P()
print(get(p), get(p), call0(p), call0(p))
P.x = property(lambda self: "second"); P.m = lambda self: "m2"
print(get(p), get(p), call0(p))
P.x = "value"; print(get(p)); p.x = "own"; print(get(p), get(P())); del p.x; print(get(p))
P.x = lambda self: "bound"; print(get(p)(), get(p).__self__ is p)
P.x = types.MethodType(lambda *a: a[0], "other"); print(get(p)())
del P.x; print(tried(get, p)); p.x = 3; print(get(p))
P.__getattr__ = lambda self, n: "asked " + n; print(get(P()), get(p))
p.m = lambda: "of p"; print(call0(p), call0(P())); del p.m; print(call0(p))


class Shape:
    def __init__(self): self.a = 1; self.x = "shape"
    def m(self): return "Shape.m"


class Other:
    x = property(lambda self: "other " + str(self.a))
    def m(self): return "Other.m"


s = Shape(); print(get(s), call0(s)); s.__class__ = Other; print(get(s), call0(s)); s.__class__ = Shape; print(get(s), call0(s))


# A descriptor whose own class learns __get__ later.
class Late: pass


class H: x = Late()


h = H(); print(type(get(h)).__name__, type(get(h)).__name__); Late.__get__ = lambda self, o, t: "late"; print(get(h), get(H))


# A property that raises, one that changes its class, one that loses it.
class Bad:
    n = 0
    @property
    def x(self):
        type(self).n += 1
        if self.n % 2: raise AttributeError("odd")
        return self.n
    def __getattr__(self, name): return "fallback " + name


b = Bad(); print([get(b) for _ in range(5)])


class Once:
    @property
    def x(self): del type(self).x; return "once"


o = Once(); print(get(o), tried(get, o))


# __slots__, with and without __dict__.
class S:
    __slots__ = ("x", "a")


class SD:
    __slots__ = ("a", "__dict__")
    x = "in class"


s = S(); print(tried(get, s)); put(s, 1); print(get(s)); put(s, 2); print(get(s)); del s.x; print(tried(get, s))
s = SD(); print(get(s)); s.x = 4; print(get(s), s.__dict__); s.__dict__ = {"x": 5}; print(get(s)); s.__dict__.clear(); print(get(s))


# Attributes made one after the other at the same places.
class Made:
    def __init__(self, n):
        for i in range(n): setattr(self, f"a{i}", i)
        self.x = n; self.y = n; self.x = -n


print([list(vars(Made(n)).items())[-2:] for n in (0, 1, 2, 0, 3, 1, 0)])
m = Made(0); d = m.__dict__; put(m, 7); d["x"] += 1; print(get(m)); d.pop("x"); d["x"] = 9; print(get(m), list(d)); put(m, 1); print(d)


class Spy:
    def __setattr__(self, n, v): object.__setattr__(self, n, (v, "spied"))


for o in (Made(0), Spy(), Made(1), Spy()): put(o, 5); print(get(o))


class Seen:
    def __del__(self): print("gone", self.n)
    def __init__(self, n): self.n = n


o = Made(0); put(o, Seen(1)); put(o, Seen(2)); print("put"); put(o, None); print("done")


# The same by getattr() and setattr(), with names made while the program runs and classes that take turns.
class Guard:
    def __setattr__(self, n, v): object.__setattr__(self, n, ("guarded", v))


class Prop:
    def __init__(self): self.d = {}
    @property
    def n1(self): return self.d.get("n1", "none")
    @n1.setter
    def n1(self, v): self.d["n1"] = v, "by the setter"


class Slots: __slots__ = ("n1",)
class Plain2: n1 = "class"; n2 = staticmethod(lambda: "static")
class Only:
    class Del:
        def __delete__(self, o): pass
    n1 = Del()


kinds = [Plain2(), Guard(), Prop(), Slots(), types.SimpleNamespace(), Plain2(), Only(), Plain2, types.ModuleType("m")]
for turn in range(3):
    for name in ("n" + str(1), "n" + str(2)):
        print([tried(setattr, o, name, turn) if turn else None for o in kinds])
        print([v if isinstance(v, (int, str, tuple)) else type(v).__name__ for v in (getattr(o, name, "no") for o in kinds)], [hasattr(o, name) for o in kinds])
    if turn == 1:
        for o in kinds[:2] + kinds[5:6]: vars(o)["n1"] = "by dict"; print(getattr(o, "n" + "1"))
        del kinds[0].n1; print(getattr(kinds[0], "n" + "1")); Plain2.n1 = property(lambda self: "prop now"); print(getattr(kinds[5], "n" + "1"), tried(setattr, kinds[5], "n" + "1", 1))
def fn(): pass
print([getattr(fn, n, "no") for n in ("odd_name", "odd_name", "__wrapped__", "__wrapped__")], hasattr(fn, "odd_name")); fn.odd_name = 1; print(getattr(fn, "odd_name", "no"), getattr(plain, "odd_name", "no")); del fn.odd_name; print(hasattr(fn, "odd_name"))
for k in range(3):                                 # many classes, each at the place of another
    for T in [type("T", (), {"x": i, "y": property(lambda self, i=i: i)}) for i in range(400)]:
        o = T(); assert (o.x, o.y, getattr(o, "x"), getattr(o, "y")) == (T.x,) * 2 * 2, (T.x, o.x, o.y)
print("ok")
