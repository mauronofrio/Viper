# __classcell__: what a metaclass does with it; cell objects.
import types
snap = None
class Meta(type):
    def __new__(cls, name, bases, ns, helper=False, drop=False, bad=None, late=False, **k):
        global snap
        snap = ns
        if helper: type("Helper", (), {})
        if drop: ns.pop("__classcell__", None)
        if bad is not None: ns["__classcell__"] = bad
        if late: return None
        return super().__new__(cls, name, bases, ns)
    def __init__(cls, *a, **k): pass
class P(metaclass=Meta): pass
print("__classcell__" in snap)
class W(metaclass=Meta, helper=True):
    def f(self): return __class__
print(W().f() is W, "__classcell__" in snap, snap["__classcell__"] is W.f.__closure__[0], hasattr(W, "__classcell__"), snap["__classcell__"].cell_contents is W)
for kw in ({"drop": True}, {"bad": 0}, {"bad": ""}, {"bad": types.CellType(5)}):
    try:
        class X(metaclass=Meta, **kw):
            def f(self): return __class__
    except (RuntimeError, TypeError) as e: print(type(e).__name__, e)
class L(metaclass=Meta, late=True):
    def f(): return __class__
print(L); B = type("B", (), snap); print(B.f() is B)
class Mro(type):
    def mro(self): print(self.__dict__["f"]() is self); return super().mro()
class M(metaclass=Mro):
    def f(): return __class__
def fmeta(name, bases, ns): return type(name, bases, dict(ns))
class F(metaclass=fmeta):
    def f(self): return __class__
print(F().f() is F)
class Twice(type):
    def __new__(cls, name, bases, ns):
        r = super().__new__(cls, name, bases, ns); type("B", (), ns); return r
try:
    class T(metaclass=Twice):
        def f(self): return __class__
except TypeError as e: print(str(e)[:20])
C = types.CellType
print(C(1) == C(1), C(1) < C(2), C() < C(0), C() == C(), C(1) >= C(2), C(1) == 1, C(1) != C(1))
for f in (lambda: hash(C(1)), lambda: C(1, 2), lambda: C(x=1), lambda: C().cell_contents, lambda: C(1) < 2):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
c = C(); c.cell_contents = 3; print(c.cell_contents); del c.cell_contents; print(repr(c)[-6:], type(c))
