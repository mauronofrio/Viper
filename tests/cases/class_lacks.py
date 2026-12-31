"""hasattr of a class, again after the class, its bases or its metaclass get the name."""
import abc


class Meta(type):
    pass


class A(metaclass=Meta): pass
class B(A): pass
class C: pass
class D(C, abc.ABC): pass


def ask(name): return [hasattr(k, name) for k in (A, B, C, D, int, dict, Meta)]


for name in "x", "__getitem__", "__len__", "__abstractmethods__", "do_not_call", "__html__", "mro", "__call__", "__annotations__":
    print(name, ask(name), ask(name))
A.x = 1
print(ask("x"), B.x)
del A.x
print(ask("x"))
Meta.x = property(lambda cls: cls.__name__)
print(ask("x"), B.x)
del Meta.x
B.x = None
print(ask("x"), ask("x"))
C.__getitem__ = lambda self, k: k
print(ask("__getitem__"), D()[3])
D.__bases__ = (A, abc.ABC) if False else D.__bases__
class Late(type):
    def __getattr__(cls, name):
        if name == "no": raise AttributeError(name)
        return name
class E(metaclass=Late): pass
print(hasattr(E, "no"), hasattr(E, "no"), hasattr(E, "yes"), E.any)
class F(abc.ABC):
    @abc.abstractmethod
    def f(self): ...
print(hasattr(F, "__abstractmethods__"), F.__abstractmethods__)
for k in range(40):
    assert not hasattr(A, f"n{k}") and not hasattr(A, f"n{k}")
    setattr(A, f"n{k}", k)
    assert getattr(B, f"n{k}") == k
