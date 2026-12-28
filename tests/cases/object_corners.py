# Corners of classes: reflected operations, special methods set to None, super(), metaclasses.
import threading, tempfile, os
def show(f, *a, **k):
    try: print(repr(f(*a, **k)).split(" at 0x")[0])
    except Exception as e: print(type(e).__name__, str(e).split(" at 0x")[0])
class D:
    def __divmod__(s, o): return "div", o
    def __rdivmod__(s, o): return "rdiv", o
class R:
    def __rdivmod__(s, o): return "R", o
show(divmod, D(), 3); show(divmod, 3, D()); show(divmod, 3.5, R()); show(divmod, "a", R()); show(divmod, R(), 1); show(divmod, object(), 1); show(divmod, 1, "a")
log = []
class A:
    def __eq__(s, o): log.append("A.eq"); return NotImplemented
    def __lt__(s, o): log.append("A.lt"); return NotImplemented
    def __gt__(s, o): log.append("A.gt"); return NotImplemented
class B(A):
    def __eq__(s, o): log.append("B.eq"); return NotImplemented
    def __gt__(s, o): log.append("B.gt"); return NotImplemented
a, b = A(), B()
for f in (lambda: a == b, lambda: b == a, lambda: a != b, lambda: a == 1, lambda: 1 == a, lambda: a < b, lambda: b < a, lambda: a > a, lambda: a == a):
    log.clear(); show(f); print(log)
class Ne:
    def __ne__(s, o): return "ne"
    def __eq__(s, o): return "eq"
show(lambda: Ne() != 1); show(lambda: 1 != Ne()); show(lambda: 1 == Ne())
print(A.__hash__, B.__hash__, Ne.__dict__["__hash__"], list.__hash__, dict.__hash__, set.__hash__); show(hash, a)
class P:
    def m(s): return "P.m"
class Q(P):
    def m(s): return "Q." + super().m()
    def bad(s): return super(Q, 5).m()
show(super, Q, 5); show(super, Q, P()); show(super, 5, 5); show(super, P, Q()); show(lambda: super(Q, Q()).m()); show(lambda: super(Q, Q).m); show(super); show(super, Q); show(Q().bad); show(lambda: super(Q, Q()).nope); show(super, Q, P)
class M(type):
    def __getattr__(c, n):
        if n.startswith("x"): return "meta " + n
        raise AttributeError("no " + n)
    def __len__(c): return 7
    def __getitem__(c, k): return "item", k
    def __iter__(c): return iter("ab")
    def __contains__(c, k): return k == 5
    def __bool__(c): return False
    def __add__(c, o): return "add", o
    def __eq__(c, o): return "meq"
    def __hash__(c): return 3
    def __repr__(c): return "<M %s>" % c.__name__
    @property
    def prop(c): return "prop of " + c.__name__
class C(metaclass=M):
    y = 1
show(lambda: C.xx); show(lambda: C.y); show(lambda: C.zz); show(getattr, C, "zz", 5); print(hasattr(C, "xq"), hasattr(C, "q"), len(C), C[1], list(C), 5 in C, bool(C), C + 1, C == 2, hash(C), C, C.prop); show(lambda: C().xx); show(lambda: C().prop); show(len, C())
class Base:
    seen = []
    def __init_subclass__(cls, /, tag=None, **k): super().__init_subclass__(**k); cls.seen.append((cls.__name__, tag))
class S1(Base, tag="t"): pass
class S2(S1): pass
def bad():
    class S3(Base, other=1): pass
show(bad); print(Base.seen); show(lambda: type("S4", (Base,), {}, tag="dyn")); print(Base.seen[-1])
def bad2():
    class S5(kw=1): pass
show(bad2); show(object.__init_subclass__, a=1); show(object.__init_subclass__)
class N(list):
    __len__ = None; __iter__ = None; __contains__ = None; __hash__ = None; __call__ = None; __add__ = None; __bool__ = None
show(len, N()); show(iter, N()); show(lambda: 1 in N()); show(hash, N()); show(lambda: N() + [1]); show(N()); show(bool, N())
class N2: __iter__ = None; __getitem__ = lambda s, i: i; __radd__ = None; __eq__ = None; __contains__ = None
show(iter, N2()); show(lambda: 1 + N2()); show(lambda: 1 in N2()); show(lambda: N2() == 1); show(lambda: reversed(N2()))
show(object, 1); show(object, a=1); show(lambda: object.__new__(P, 1)); show(P, 1); show(lambda: P().__init__(1)); show(object.__new__); show(object.__new__, 5); show(lambda: object().x); show(setattr, object(), "x", 1)
class W:
    def __new__(cls, *a): return super().__new__(cls)
class I:
    def __init__(self, *a): pass
class W2:
    def __new__(cls, *a): return super().__new__(cls, *a)
show(W, 1); show(I, 1); show(W2, 1); show(lambda: object.__init__(I(), 1)); show(lambda: object.__init__(P(), 1))
class Idx:
    def __index__(s): return 2
show(lambda: [1, 2, 3][Idx()]); show(range, Idx()); show(lambda: "ab" * Idx()); show(lambda: 5 + Idx()); show(hex, Idx()); show(int, Idx()); show(float, Idx()); show(round, 1.2345, Idx())
class Str:
    def __str__(s): return 5
    def __repr__(s): return None
    def __format__(s, f): return 3
    def __bool__(s): return 2
    def __len__(s): return -1
    def __hash__(s): return "x"
    def __index__(s): return "i"
    def __iter__(s): return 5
    def __contains__(s, x): return "yes"
for f in (str, repr, format, bool, len, hash, hex, iter, list, lambda x: 3 in x, lambda x: f"{x}", lambda x: "%s" % x): show(f, Str())
