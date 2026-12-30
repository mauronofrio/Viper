# Methods called through super(): every kind of thing that may be found there
class A:
    attr = 5
    def m(self, *a, **k): return "A.m", type(self).__name__, a, k
    @classmethod
    def c(cls, x=0): return "A.c", cls.__name__, x
    @staticmethod
    def s(x=0): return "A.s", x
    @property
    def p(self): return lambda *a: ("A.p", type(self).__name__, a)
    lam = lambda self, x: ("lam", type(self).__name__, x)
    size = len
    def __len__(self): return 7
    def __getattr__(self, n): return lambda *a: ("getattr", n, a)
class Mix(A):
    def m(self, *a, **k): return ("Mix",) + super().m(*a, **k)
class B(A):
    def __init__(self, *a): super().__init__(); self.m = lambda *a: "own m"; self.args = a
    def m(self): return "B.m"
    def go(self): return super().m(1, 2, k=3), super().m(*range(12)), super().m(), super().c(4), super().s(5), super().p(6), super().lam(7), super().size(), super().__len__(), super().attr, super().__eq__(self), super().__str__()[:5]
    def bad(self): return super().missing(1)
    def arity(self): return super().lam()
    @classmethod
    def make(cls): return super().__new__(cls), super().c(8), super().m(cls(), 9)
class C(B, Mix):
    def m(self): return "C.m"
def show(f, *a):
    try: r = f(*a)
    except Exception as e: r = type(e).__name__, str(e)
    print(r)
for k in (B, C):
    x = k(1); show(x.go); show(x.bad); show(x.arity); r = k.make(); print(type(r[0]).__name__, r[1:])
x = B(); s = super(B, x); show(s.m, 1); show(lambda: s.m(2)); show(lambda: s.nothing()); f = s.m; print(f(3), f.__self__ is x)
def late(self, *a): return "late", a
A.m = late; show(lambda: s.m(4)); show(x.go); del A.m; show(lambda: s.m(5)); show(lambda: super(B, 5).m())
class L(list):
    def append(self, v): super().append(v * 2); return super().pop()
    def __init__(self, *a): super().__init__(*a); super().append(0)
class L2(L):
    def append(self, v): return super().append(v + 1)
l = L2([1]); print(l.append(4), l)
class D(dict):
    def __setitem__(self, k, v): super().__setitem__(k, v + 1)
    def get(self, k, d=None): return super().get(k, d), super().__contains__(k)
d = D(); d["a"] = 1; print(d.get("a"), d.get("z", 3), d)
class E(Exception):
    def __init__(self, a, b=2): super().__init__(a); self.b = b
    def __str__(self): return "E:" + super().__str__()
print(E(1), repr(E(1, 3)), E(4).args)
class Desc:
    def __get__(self, o, t=None): return lambda *a: ("desc", o is not None, a)
class F: d = Desc()
class G(F):
    def t(self): return super().d(1)
print(G().t())
class Dead:
    def m(self): del Dead.m; return self.__class__.__name__
class Alive(Dead):
    def m(self): return super().m()
print(Alive().m()); show(Alive().m)
