"""The same place of the program reads an attribute of a class many times, while classes change under it."""
class Meta(type):
    @property
    def p(cls): return "meta " + cls.__name__
    q = "of meta"
    def __getattr__(cls, n):
        if n.startswith("dyn"): return n
        raise AttributeError(n)
class A(metaclass=Meta):
    x = 1; p = "of class"; q = "of class"
    def f(self): return "f"
    @classmethod
    def c(cls): return cls.__name__
    @staticmethod
    def s(): return "s"
class B(A): pass
class C(B): x = 3
class Plain:
    x = [1]; y = None
class Desc:
    def __init__(self, v): self.v = v
class Watch(type):
    def __getattribute__(cls, n): return ("asked", n) if n == "x" else type.__getattribute__(cls, n)
class W(metaclass=Watch): x = 5


def x(o): return o.x
def all_of(o):
    r = []
    for g in (lambda: o.x, lambda: o.p, lambda: o.q, lambda: o.f(None) if o.f.__class__.__name__ == "function" else o.f(), lambda: o.c(), lambda: o.s(), lambda: o.dyn1, lambda: o.none):
        try: r.append(g())
        except (AttributeError, TypeError) as e: r.append(type(e).__name__)
    return r


for _ in range(3): print(*(x(o) for o in (A, B, C, A(), C(), Plain, W, Plain())))
for _ in range(2):
    for o in (A, B, C, Plain, A(), C()): print(all_of(o))
for step in range(10):
    print(step, *(v.v if isinstance(v, Desc) else type(v).__name__ if isinstance(v, property) else v for v in (x(A), x(B), x(C), x(B()), x(Plain) if step < 9 else 0)))
    if step == 0: A.x = 10
    if step == 1: B.x = 20
    if step == 2: del B.x
    if step == 3: C.__bases__ = (A,); A.x = Desc(7); print(type(A.x).__name__, A.x.v)
    if step == 4: Desc.__get__ = lambda self, o, t=None: (self.v, o is None, t.__name__)
    if step == 5: del Desc.__get__; A.x = property(lambda s: "prop")
    if step == 6: Plain.x.append(2); A.x = "end"
    if step == 7: Meta.x = property(lambda c: "from meta")
    if step == 8: del Meta.x; Plain.x = lambda: 5
def make(i):
    class T: v = i
    return T
print(A().f.__class__ is type(A().f), A().f.__class__.__name__, [].append.__class__.__name__, A.c.__class__.__name__, A.f.__class__.__name__)
# an object of a class and the class itself, in turn at the same place
class Both:
    v = "class's"; w = "class's"
    def __init__(self): self.v = "own"
def v(o): return o.v
def setv(o, k): o.v = k; return o.v
b = Both(); print(v(b), v(b), v(Both), v(Both), v(b), v(Both), [v(o) for o in (b, Both) * 3], [v(o) for o in (Both, b) * 3])
print([setv(o, k) for k, o in enumerate((b, b, Both, b, Both, Both, b, b))], b.v, Both.v)
b.__dict__; print([v(o) for o in (b, b, Both, Both, b)], [o.w for o in (b, Both, b, Both)])
print([make(i).v for i in range(300)][::50], sum(make(i).v for i in range(2000)))
def enc(s, e): return s.encode(e)
def dec(s, e): return s.decode(e)
for e in ("iso-8859-1", "latin-1", "utf-8", "ascii", "utf-16-le", "cp037", "UTF8", "ISO-8859-1", "nope", "".join(["utf", "-8"])):
    for s in ("abc", "", "h\xe9", "\u20ac"):
        for _ in range(2):
            try: b = enc(s, e); r = b, dec(b, e)
            except (UnicodeError, LookupError) as x: r = type(x).__name__, str(x)
        print(e, r)
