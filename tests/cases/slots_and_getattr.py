import weakref
from typing import Generic, TypeVar
T = TypeVar("T")
class Memo:
    __slots__ = ()
    def _fallback(self, key): raise AttributeError(key)
    def __getattr__(self, key):
        if key.startswith("_memoized_attr_"): raise AttributeError(key)
        elif hasattr(self.__class__, f"_memoized_attr_{key}"):
            v = getattr(self, f"_memoized_attr_{key}")(); setattr(self, key, v); return v
        else: return self._fallback(key)
class Ref(Memo, Generic[T]):
    __slots__ = ("ref",)
    ref: "weakref.ref"
    def _memoized_attr_ref(self): return weakref.ref(self)
class D(Ref[T]):
    __slots__ = ("name", "__weakref__")
    name: str
    def __init__(self): self.name = "n"
d = D(); print(d.ref() is d, d.name)
try: d.zzz
except AttributeError as e: print(e)
def own(o): return o.ref
a, b, c = D(), D(), D()
print([own(x)() is x for x in (a, b, a, c, b)])
class P(Memo):
    __slots__ = ("k",)
    def __getattr__(self, n): return "made " + n
def k(o): return o.k
p, q = P(), P(); p.k = 1; print(k(p), k(q), k(p)); del p.k; print(k(p), hasattr(p, "k"), getattr(q, "k"))
import functools
class W:
    @property
    def bad(self): return self.nothing
    @functools.cached_property
    def worse(self): raise AttributeError("inside")
    def __getattr__(self, n): return "asked " + n
class Z:
    def __get__(self, o, t): raise AttributeError("descr")
class Y(W): z = Z()
def g(o): return o.bad, o.worse, getattr(o, "z", 0)
print(g(W()), g(Y()), g(Y()), Y().z)
