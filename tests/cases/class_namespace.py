# What a class statement puts in the namespace, and subclasses of property and of iterators.
class PropertySub(property): "x"
class NoDoc:
    @property
    def __doc__(self): raise AttributeError
print(property(NoDoc()).__doc__)
print(PropertySub(NoDoc()).__doc__)
class SP(property): __slots__ = ("foo",)
def g1(s): return 1
def g2(s): "doc 2"
def g3(s): "doc 3"
p = property(g2); p.__doc__ = "user"; print(p.getter(g3).__doc__)
p = property(g1); p.__doc__ = "user"; print(p.getter(g2).__doc__, p.setter(g2).__doc__)
class En(enumerate): pass
e = En("ab"); print(iter(e) is e, list(e))
class Z(zip): pass
z = Z("ab", "cd"); print(iter(z) is z, next(z), [x for x in z])
class M(type): pass
def test(name):
    m = M(name, (M,), {}); super(M, type(m)).__setattr__(m, "bar", 1); print(m.bar)
test("foo1")
T = type("T", (), {"y": 1}); print(list(vars(T))[:2], T.__module__)
try: int(memoryview(b"100"), 2)
except TypeError as e: print(e)
def deco(c): return c
@deco
class A:
    def f(self): self.a = 1; self.b, self.c = 1, 2; self.d += 1; self.e: int = 3; self.g.h = 1; del self.z
    def g(this): this.q = 1
    def h(self):
        for self.i in (): pass
        with open("x") as self.j: pass
        def inner():
            self.k = 1
            class In:
                def m(self): self.l = 2
        [0 for self.m in ()]
        self.n[0] = 1; lambda: setattr(self, "o", 1)
        import os as x
    self = type("", (), {})(); self.p = 1
print(A.__firstlineno__, sorted(A.__static_attributes__)); print([x for x in vars(A) if x not in ("__dict__", "__weakref__")]); print([x for x in dir(A) if x not in dir(object)])
class B(A): pass
print(B.__firstlineno__, B.__static_attributes__)
class S: __slots__ = ("a",); x = 1
print(list(vars(S)))
class E(Exception):
    pass
print(list(vars(E))[:3])
class I(int):
    def __init__(self): self.v = 1
print(list(vars(I))[:4])
class Meta(type):
    def __new__(c, n, b, ns):
        print(list(ns)); return super().__new__(c, n, b, ns)
class A(metaclass=Meta):
    x = 1
    y: int = 2
    def f(self): pass
class B(metaclass=Meta): pass
class Pre(Meta):
    @classmethod
    def __prepare__(c, n, b): return {"zero": 0}
class D(metaclass=Pre):
    print(sorted(locals())); print(zero, __qualname__, __module__)
class E:
    print(__qualname__, list(locals()))
    class F: print(__qualname__)
class D2(dict):
    @classmethod
    def make(cls, x):
        d = super().fromkeys(x); super().__setitem__(d, "k", 1); super().update(d, z=2)
        return type(d).__name__, super().__repr__(d), super().__len__(d)
    def __init_subclass__(cls, **kw): super().__init_subclass__(**kw); print("sub", cls.__name__)
class D3(D2): pass
print(D2.make("ab"), D3.make("c"), super(D2, D2).__setitem__)


class Own:                              # dir() asks for __dict__, which may be a property
    def __init__(self): object.__setattr__(self, "hidden", 1)
    @property
    def __dict__(self): return {"zz": 1, "aa": 2}


class Odd:
    @property
    def __dict__(self): return 5


print([x for x in dir(Own()) if not x.startswith("__")], vars(Own()), [x for x in dir(Odd()) if not x.startswith("__")])
