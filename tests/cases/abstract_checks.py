# ABCMeta: hooks, registered classes, __class__ of a proxy, the old decorators; dictionaries changed while they are merged.
import abc, collections, copy, pickle
from inspect import isabstract
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
class A(metaclass=abc.ABCMeta): pass
class B: pass
class C(metaclass=abc.ABCMeta): pass
print(issubclass(B, A), A.register(B) is B, issubclass(B, A), isinstance(B(), (A,)))
class B1(B, metaclass=abc.ABCMeta): pass
class C1(C): pass
B1.register(C1); print(issubclass(C, B), issubclass(C, B1), issubclass(C1, A), issubclass(C1, B), issubclass(C1, B1), issubclass(C1, (int, A)))
class H(metaclass=abc.ABCMeta):
    @classmethod
    def __subclasshook__(cls, k):
        if cls is H: return "foo" in k.__dict__
        return NotImplemented
class F: foo = 1
print(issubclass(H, H), issubclass(F, H), isinstance(F(), H))
class Proxy:
    @property
    def __class__(self): return B
print(isinstance(Proxy(), A), isinstance(Proxy(), B), issubclass(type(Proxy()), A))
for bad in (None, lambda x: [], lambda: 42, lambda: [42]):
    class S(metaclass=abc.ABCMeta): __subclasses__ = bad
    try: issubclass(int, S)
    except TypeError: print("TypeError")
show("not a class", issubclass, 5, A); show("register", A.register, 5); show("cycle", C1.register, C)
for deco in (abc.abstractmethod, abc.abstractproperty, abc.abstractclassmethod, abc.abstractstaticmethod):
    class X(metaclass=abc.ABCMeta):
        @deco
        def foo(self): pass
    class Y(X): pass
    class Z(X): foo = 5
    print(X.__abstractmethods__, isabstract(X), isabstract(Y), isabstract(Z)); show("make", Y)
class E(metaclass=abc.ABCMeta):
    @abc.abstractclassmethod
    def foo(cls): return cls.__name__
class G(E):
    @classmethod
    def foo(cls): return super().foo()
print(G.foo(), G().foo(), isabstract(int), isabstract(5))
class K:
    def __hash__(self): return 0
    def __eq__(self, o): other.clear(); return False
other = dict((i, 0) for i in range(1, 1337)); other[K()] = 0
show("merge", {K(): 0, 1: 1}.update, other)
class Rev(dict):
    def keys(self): return reversed(list(dict.keys(self)))
    __iter__ = keys
print(list(dict(Rev(a=1, b=2, c=3)).items()), list({**Rev(a=1, b=2)}), {}.setdefault(3), type(copy.copy(Rev(a=1))).__name__)
class Q:
    h = e = 0
    def __hash__(self): Q.h += 1; return 42
    def __eq__(self, o): Q.e += 1; return self is o
y = {Q(): 5}; y.setdefault(Q(), []); print(Q.h, Q.e)
class S1(set): pass
class Rep:
    def __repr__(self): return repr(self.v)
r = Rep(); w = S1([r]); r.v = w; print(repr(w), str(w))
r = reversed([1, 2]); next(r), next(r); j = pickle.loads(pickle.dumps(r)); print(type(j).__name__, list(j), list(r), type(pickle.loads(pickle.dumps(r))).__name__)
class SB(str):
    def __bytes__(self): return b"own"
print(bytes(SB("€")), bytes(SB("€"), "iso8859-15")); show("enc", bytes, encoding="ascii"); show("err", bytearray, errors="ignore"); show("str", str, 1, encoding=1)
