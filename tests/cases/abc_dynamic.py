import _py_abc
import abc
import collections.abc


def show(f, *a):
    try: print(f(*a))
    except Exception as e: print(type(e).__name__, e)


def names(c): return sorted(c.__abstractmethods__)


for meta in (abc.ABCMeta, _py_abc.ABCMeta):
    class C(metaclass=meta):
        @abc.abstractmethod
        def foo(self): return 3

        @property
        @abc.abstractmethod
        def bar(self): return 4

    class D(C):
        def foo(self): return super().foo()

    class E(D):
        bar = 5

    print(names(C), names(D), names(E), E().foo(), E.__flags__ >> 20 & 1, C.__flags__ >> 20 & 1)
    show(C)
    show(D)
    D.bar = 1                    # not looked at again, until somebody asks for it
    show(D)
    print(abc.update_abstractmethods(D) is D, names(D), type(D()) is D)
    class Late(metaclass=meta): pass
    Late.foo = C.__dict__["foo"]
    print(type(Late()).__name__, names(Late))
    abc.update_abstractmethods(Late)
    print(names(Late))
    show(Late)
    Late.__abstractmethods__ = frozenset(["x", "y"])
    show(Late)
    Late.__abstractmethods__ = ()
    print(type(Late()).__name__)

    class R(metaclass=meta): pass
    class S(R): pass
    class T: pass
    t = meta.register(R, T) if meta is abc.ABCMeta else R.register(T)
    print(t is T, isinstance(T(), R), issubclass(T, R), issubclass(T, S))
    S.register(int)
    print(issubclass(int, R), isinstance(5, R), issubclass(bool, S))
    show(R.register, 5)
    show(S.register, R)
    show(issubclass, 5, R)

    class H(metaclass=meta):
        @classmethod
        def __subclasshook__(cls, o):
            if cls is H: return "zap" in o.__dict__
            return NotImplemented
    class Z: zap = 1
    print(issubclass(Z, H), issubclass(T, H), isinstance(Z(), H))

    class Fails:
        def __init_subclass__(cls, **kw): print("sub", cls.__name__, kw)
    class Kw(Fails, metaclass=meta, a=1): pass

class Plain:
    def foo(self): pass
print(abc.update_abstractmethods(Plain) is Plain, hasattr(Plain, "__abstractmethods__"))
a = abc.get_cache_token()
class N(abc.ABC): pass
N.register(str)
print(abc.get_cache_token() > a, issubclass(str, N), abc.ABC.__abstractmethods__, abc.ABC.__slots__)
print(collections.abc.Sized.__abstractmethods__, issubclass(list, collections.abc.Sized))
def g(): pass
print(hasattr(g, "__isabstractmethod__"), abc.abstractmethod(g).__isabstractmethod__, property(g).__isabstractmethod__, classmethod(g).__isabstractmethod__, staticmethod(g).__isabstractmethod__)
import os


class P:
    def __fspath__(self): return "p"
class Q(os.PathLike): pass


print(isinstance(P(), os.PathLike), issubclass(str, os.PathLike), type(os.PathLike).__name__, os.PathLike[str])
show(Q)
