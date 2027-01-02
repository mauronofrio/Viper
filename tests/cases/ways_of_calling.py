"""Calls by all their ways: the counts that fit and those that do not, classes with and without their own __new__, __init__ and __call__."""
import functools
import sys


def tried(f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:
        return type(e).__name__, str(e)


def f0(): return "f0"
def f1(a): return a
def f2(a, b=2): return a, b
def fk(a, *, k=5): return a, k
def fr(a, *, k): return a, k
def fs(*a): return a
def fb(a, *r, k=1, **kw): return a, r, k, kw
def fp(a, /, b): return a, b
def many(a, b, c, d, e, f, g, h, i, j, k=11, l=12, m=13, n=14): return a, j, k, n
def gen(a, b=3): yield a; yield b


for f in (f0, f1, f2, fk, fr, fs, fb, fp):
    print(f.__name__, tried(f), tried(f, 1), tried(f, 1, 2), tried(f, 1, 2, 3), tried(f, 1, k=3), tried(f, 1, b=4), tried(f, a=1), tried(f, *(), **{}), tried(f, *[7], **{}))
print(tried(many, *range(9)), tried(many, *range(10)), tried(many, *range(13)), many(*range(10), n=0), tried(many, *range(15)))
print(list(gen(1)), list(gen(1, 2)), list(gen(a=5)), tried(gen))
print(() is (), fs() is (), fs() is fs(), tuple() is (), tuple([]) is (), (1, 2)[:0] is (), fs(*[]) is (), id(fs()) == id(()))
f2.__defaults__ = (9,); fk.__kwdefaults__ = {"k": 8}; print(f2(1), f2(1, 0), fk(1)); f2.__defaults__ = None; print(tried(f2, 1), f2(1, 2)); f2.__defaults__ = (1, 2); print(f2(), f2(5), f2(5, 6))


class M:
    def m0(self): return "m0"
    def m1(self, a): return "m1", a
    def md(self, a=1, *, k=2): return "md", a, k
    def ms(self, *a, **k): return a, k
    @staticmethod
    def st(a): return "st", a
    @classmethod
    def cl(cls, a): return cls.__name__, a
    def __call__(self, *a): return "called", a


m = M()
for o in (m, M):
    print([tried(lambda: o.m0()), tried(lambda: o.m1(1)), tried(lambda: o.m1()), tried(lambda: o.m1(1, 2)), tried(lambda: o.md(3, k=4)), tried(lambda: o.st(5)), tried(lambda: o.cl(6)), tried(lambda: o.ms(*[1, 2, 3, 4, 5, 6, 7, 8, 9], z=1))])
b = m.m1; print(b(1), tried(b), m(), m(1), m(*range(9)), functools.partial(m.m1, 4)(), functools.partial(M.m1, m)(5), b.__call__(3))
m.m0 = lambda: "own"; print(m.m0()); del m.m0; print(m.m0())
M.m0 = len; print(tried(lambda: m.m0())); M.m0 = functools.partial(f2, 3); print(m.m0()); M.m0 = m; print(m.m0(1)); M.m0 = M; print(type(m.m0()).__name__)


# A method that replaces itself, a bound method that loses its object, an object that goes while it runs.
class R:
    def m(self):
        R.m = lambda self: "new"; return "old"
    def go(self): global keep; keep = None; return self.v
    def __init__(self): self.v = [1, 2]


r = R(); print(r.m(), r.m()); keep = R(); print(keep.go()); keep = R().go; print(keep())


def swap():
    global swap
    swap = lambda: "second"; return "first"


print(swap(), swap())


# Making objects.
class A:
    def __init__(self, a, b=2): self.a, self.b = a, b


class N:
    def __new__(cls, *a): r = object.__new__(cls); r.made = a; return r


class Ni(N):
    def __init__(self, x): self.x = x


class Not:
    def __new__(cls): return 5
    def __init__(self): print("never")


class Ret:
    def __init__(self, v): return v


class Deep(A):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.c = 3


class Empty: pass
class Eleven:
    def __init__(self, *a): self.n = len(a)
class Ten:
    def __init__(self, a, b, c, d, e, f, g, h, i): self.n = i


print(vars(A(1)), vars(A(1, 3)), vars(A(b=1, a=0)), tried(A), tried(A, 1, 2, 3), tried(A, 1, c=2))
print(N(1, 2).made, vars(Ni(4)), tried(Ni), Not(), tried(Ret, None).__class__, tried(Ret, 3), vars(Deep(1, b=5)), tried(Empty, 1), type(Empty()).__name__, Eleven(*range(11)).n, Ten(*range(9)).n)
A.__init__ = lambda self: setattr(self, "late", 1); print(vars(A())); A.__new__ = lambda cls: "text"; print(A()); del A.__new__, A.__init__


class Meta(type):
    def __call__(cls, *a): print("meta", a); return super().__call__(*a)


class Quiet(type): pass
class Wm(metaclass=Meta):
    def __init__(self, a): self.a = a
class Wq(metaclass=Quiet):
    def __init__(self, a): self.a = a


print(Wm(1).a, Wq(2).a); Quiet.__call__ = lambda cls, *a: ("quiet", a); print(Wq(3)); del Quiet.__call__; print(Wq(4).a)


class Ini:
    def __init__(self, f): self.f = f
    def __get__(self, o, t): return functools.partial(self.f, o)


class Odd:
    __init__ = Ini(lambda self, a: setattr(self, "z", a))
class Stat:
    @staticmethod
    def __init__(a=None): print("static", a)


print(Odd(1).z); Stat(); Stat(2)


class L(list):
    def __init__(self, *a): super().__init__(a)
class T(tuple):
    def __new__(cls, *a): return super().__new__(cls, a)
class E(Exception):
    def __init__(self, a): self.a = a
class I(int):
    def __init__(self, v): self.v = v


print(L(1, 2), T(1, 2), T() == (), T() is (), E(3).a, E(3).args, I(7) + I(1).v)
print(int("5"), list("ab"), dict(a=1), tuple("ab"), set([1]), str(5), bool(0), float("1.5"), type(5), type("X", (), {})().__class__.__name__, object().__class__, tried(int, "x"), tried(list, 1, 2), tried(dict, 1), tried(tuple, a=1))


# The depth of the stack and the lines, by every way.
def down(n): return n if n == 0 else m2.down(n - 1)
class M2:
    def down(self, n): return K2(n).n
class K2:
    def __init__(self, n): self.n = down(n)


m2 = M2(); print(down(50)); sys.setrecursionlimit(300); print(tried(down, 2000)[0]); sys.setrecursionlimit(1000); print(down(50))


class Tb:
    def __init__(self, a): self.go(a)
    def go(self, a): (lambda: self(a))()
    def __call__(self, a): raise ValueError(a)


try:
    Tb(1)
except ValueError as e:
    t = e.__traceback__
    while t: print(t.tb_frame.f_code.co_name, t.tb_lineno); t = t.tb_next


# join: the single string itself, subclasses, text beyond ASCII, what is wrong.
class Str(str): pass


one = "".join(["a", "bc"]); sub = Str("x")
print(",".join([one]) is one, ",".join((one,)) is one, type(",".join([sub])).__name__, ",".join([]), repr("".join(())), "é".join(["à", "b", ""]), len("é".join(["à", "b", ""])), ", ".join(("a", sub, "b")), Str("-").join("abc"))
for bad in ([1], ["a", 2], ("a", None), ["a", b"b"], 5, None): print(tried(",".join, bad))
print("".join(x for x in "abc"), "-".join({"k": 1}), "\0".join(["a", "b"]) == "a\0b", "\ud800".join(["a", "b"]) == "a\ud800b", ("\ud83d" "" "\ude00") == "".join(["\ud83d", "\ude00"]), len("".join(["\ud83d", "\ude00"])))


# Methods called on classes and class methods called on objects, with a metaclass that has a say.
class Mt(type):
    def both(cls): return "of the metaclass"
    say = property(lambda cls: lambda *a: ("property of the metaclass", a))
class Cm(metaclass=Mt):
    @classmethod
    def cm(cls, *a, k=0): return cls.__name__, a, k
    @staticmethod
    def sm(*a): return a
    def fn(self, *a): return type(self).__name__, a
    both = classmethod(lambda cls: "of the class"); say = staticmethod(lambda *a: ("of the class", a)); odd = classmethod(len); part = staticmethod(functools.partial(f2, 1)); prop = classmethod(property(lambda cls: lambda: 1)) if sys.version_info < (3, 13) else None
class Cs(Cm): pass


i = Cs(); i2 = Cs(); i2.cm = lambda *a: ("own", a)
for o in (Cm, Cs, i, i2, Cm, i):
    print(o.cm(), o.cm(1, k=2), tried(lambda: o.cm(z=1)), o.sm(1, 2), tried(lambda: o.fn(1)), tried(lambda: o.fn()), tried(lambda: o.both()), tried(lambda: o.say(1)), tried(lambda: o.odd()), o.part(5))
Cm.cm = classmethod(lambda cls: "changed"); print(Cs.cm(), i.cm(), i2.cm()); Cs.cm = staticmethod(lambda: "static now"); print(Cs.cm(), i.cm(), Cm.cm()); Cs.cm = 5; print(tried(lambda: i.cm()), tried(lambda: Cs.cm())); del Cs.cm; print(i.cm())
print(dict.fromkeys("ab"), int.from_bytes(b"\1\2", "big"), str.upper("a"), M.cl(1), M.st(2), tried(lambda: Cm.missing()))


# % with strings and whole numbers, and what is next to it.
for f, a in (("%s", "a"), ("%s-%s", ("a", 2)), ("%d%%", 5), ("%%", ()), ("%%", "a"), ("%", "a"), ("%s %", ("a",)), ("%s", ("a", "b")), ("%s%s", "a"), ("%d", "a"), ("%s", True), ("%d", True), ("%s", 1 << 70), ("é%sü", "à"), ("%5s|%-3d", ("a", 4)), ("no", ()), ("no", 1), ("no", "a"), ("%s", ("a%s",)), ("%(a)s", "x"), ("%s", sub), ("%s%s", (sub, one)), ("", "")):
    print(repr(tried(lambda: f % a)))


# __closure__ and co_freevars are there when somebody asks.
def outer(b, a):
    def inner(c=1): return a, b, c
    def other(): return b
    def write(v): nonlocal a; a = v
    return inner, other, write


x, y, w = outer("B", "A"); print(x.__code__.co_freevars, [c.cell_contents for c in x.__closure__], y.__closure__[0] is x.__closure__[1], x.__closure__ is x.__closure__)
w("new"); print(x(), x.__closure__[0].cell_contents); x.__closure__[1].cell_contents = "by cell"; print(x(), y(), f0.__closure__, f0.__code__.co_freevars)
import types
g = types.FunctionType(y.__code__, globals(), "g", None, (types.CellType("given"),)); print(g(), g.__closure__[0].cell_contents, g.__code__.co_freevars)
x, y, w = outer("B", "A"); print(y.__code__ is y.__code__, types.FunctionType(x.__code__, globals(), "h", (7,), x.__closure__)(), tried(setattr, y, "__closure__", ()))
