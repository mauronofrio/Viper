# super objects that wait for an instance, super() for proxies, methods that stay bound, mro() of a metaclass.
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
class A:
    def meth(self, a): return "A(%r)" % a
    @classmethod
    def c(cls): return cls.__name__
    @property
    def p(self): return "A.p"
class C(A):
    def meth(self, a): return "C(%r)" % a + self.__super.meth(a)
    def c(self): return "no"
    p = 5
C._C__super = super(C)
class D(C):
    def meth(self, a): return "D" + self._C__super.meth(a)
print(C().meth(3), D().meth(4), C()._C__super.p, D()._C__super.c(), C._C__super.__self__, C._C__super.__thisclass__, C._C__super.__self_class__, repr(C._C__super))
s = super(C); d = D(); b = s.__get__(d, D)
print(b.meth(1), b.__self__ is d, b.__self_class__, s.__get__(None, C) is s, b.__get__(C(), C) is b)
show("unbound", lambda: s.meth); show("other", s.__get__, 5); show("other", super, C, 5); show("other", super, C, A); show("other", super, C, A()); show("arg", super, 5); show("args", super, C, d, 1); show("kw", super, x=1); show("bound none", super, C, None)
class Auto(type):
    def __new__(meta, name, bases, ns):
        cls = super().__new__(meta, name, bases, ns); setattr(cls, f"_{name}__up", super(cls)); return cls
class M(metaclass=Auto):
    def go(self): return "M"
class N(M):
    def go(self): return "N" + self.__up.go()
class O(M):
    def go(self): return "O" + self.__up.go()
class P(O, N):
    def go(self): return "P" + self.__up.go()
print(P().go())
class Proxy:
    def __init__(self, obj): self.__obj = obj
    def __getattribute__(self, name): return object.__getattribute__(self, name) if name.startswith("_Proxy__") else getattr(self.__obj, name)
class B1:
    def f(self): return "B1.f"
class C1(B1):
    def f(self): return super(C1, self).f() + "->C1.f"
print(C1.f(Proxy(C1())))
class W:
    def me(self): return self
w, x = W(), A(); x.me = w.me.__get__(x, A); print(x.me() is w, w.me.__get__(x) == w.me, W.me.__get__(w)() is w, W.me.__get__(None, W) is W.me)
class Order(type):
    def mro(cls): return [cls, Q1, object] if cls.__name__ == "Late" else super().mro()
class Q1(metaclass=Order): who = "Q1"
class Q2(Q1): who = "Q2"
class Late(Q2): pass
print(Late.who, [k.__name__ for k in Late.__mro__], [k.__name__ for k in Q2.mro()], isinstance(Late(), Q2), issubclass(Late, Q2))
class Bad(type):
    def mro(cls): return [cls, 5]
show("bad", Bad, "Z", (), {})
for a in ((type(None), object), (W, type(None)), (type(None), W), (bool,), (type(...),), (range,), (slice,), (type(show),), (type(len),), (type(iter([])),), (memoryview,), (type({}.keys()),)): show(f"base {a[0].__name__}", lambda: type("X", a, {}).__name__)
class G: __slots__ = ["a", "b"]
class H: __slots__ = ["b", "a"]
class J: __slots__ = ["c", "b"]
class L(H): __slots__ = ["e"]
g = G(); g.a = 1; g.__class__ = H; print(type(g) is H, g.a)
for k in (J, L, W, int): show(k.__name__, setattr, g, "__class__", k)
for t in (int, float, bool, str, tuple, list, dict, set, bytes, complex, bytearray, frozenset, range, slice): show(t.__name__, t, bogus=1)
print(str(object=b"abc", errors="strict"), complex(imag=42, real=666))
class V: __slots__ = ["__weakref__"]
class U: __slots__ = ["__dict__"]
v, u = V(), U(); u.foo = 42; print(hasattr(v, "__weakref__"), hasattr(v, "__dict__"), hasattr(u, "__dict__"), hasattr(u, "__weakref__"), u.__dict__)
class VU(V, U): __slots__ = []
v = VU(); v.q = 1; print(hasattr(v, "__weakref__"), v.__dict__)
