class C:
    x = 1
    def m(self): pass


def g(): yield


lost = []
for v in (object, C, C(), int, 5, 2.5, "s", b"b", [1], (1,), {1: 2}, {1}, range(3), None, len, C.m, C().m, g(), ValueError("x"), ValueError, type, property(), slice(1), 1j, bytearray(b"x"), memoryview(b"x"), frozenset(), NotImplemented, ..., iter([]), {}.keys(), super(C, C()), staticmethod(len), classmethod(len)):
    for n in dir(v):
        if not hasattr(v, n):
            lost.append((type(v).__name__, n))
print([x for x in lost if x not in (("type", "__abstractmethods__"), ("type", "__annotations__"), ("property", "__name__"))])
c, d = C(), C()
print(c.__ge__(d), object.__lt__(c, d), c.__le__(d) is NotImplemented, C.__ge__(c, d))
try:
    c < d
except TypeError as e:
    print(e)
print((5).__ge__(4), "a".__lt__("b"), [1].__gt__([0]), (5).__ge__("a"))
from abc import ABC, abstractmethod
class I(ABC):
    @abstractmethod
    def b(self): ...
    @property
    @abstractmethod
    def a(self): ...
class J(I):
    def b(self): pass
class K(J): a = 1
print(sorted(I.__abstractmethods__), J.__abstractmethods__, K.__abstractmethods__, hasattr(int, "__abstractmethods__"))
class A:
    def f(self): return super().__repr__()
    def g(self): return 1
def mk():
    x = 1
    def h(): return x
    return h
print(A.g.__closure__, mk().__closure__[0].cell_contents, len(A.f.__closure__), A.f.__closure__[0].cell_contents is A, A.f.__code__.co_freevars, mk().__code__.co_freevars)
from functools import partialmethod, partial
class P:
    def _s(self, k=None): return k
    q = partialmethod(_s, k=3)
    def __eq__(self, o): return self is o
    __init__ = partialmethod(_s, k=None)
    __hash__ = object.__hash__
print(P().q())
import weakref
w = weakref.WeakSet(); p = P(); w.add(p); print(len(w)); del p; print(len(w))
def gg(): yield
print(P().__eq__.__func__ is P.__eq__)
