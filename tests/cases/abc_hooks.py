import abc, collections.abc
class H(abc.ABC):
    @classmethod
    def __subclasshook__(cls, c):
        if cls is H: return any("run" in k.__dict__ for k in c.__mro__) or NotImplemented
        return NotImplemented
    @abc.abstractmethod
    def run(self): ...
class R:
    def run(self): pass
class No: pass
class Sub(H): 
    def run(self): return 1
class Reg: pass
H.register(Reg)
print(isinstance(R(), H), isinstance(No(), H), issubclass(R, H), isinstance(Sub(), H), isinstance(Reg(), H), isinstance(R(), Sub), H.__subclasses__())
class M(type):
    def __instancecheck__(cls, o): return o == 5 or super().__instancecheck__(o)
    def __subclasscheck__(cls, c): return c is int or super().__subclasscheck__(c)
class X(metaclass=M): pass
class Y(X): pass
print(isinstance(5, X), isinstance(Y(), X), isinstance(3, X), issubclass(int, X), issubclass(Y, X), issubclass(str, X), type.__instancecheck__(int, 3), int.__instancecheck__("a"), type.__subclasscheck__(int, bool))
class AM(abc.ABCMeta):
    def __instancecheck__(cls, o): return o is None or abc.ABCMeta.__instancecheck__(cls, o)
class Z(metaclass=AM): pass
Z.register(str); print(isinstance(None, Z), isinstance("", Z), isinstance(1, Z), issubclass(str, Z), hasattr(3, "__instancecheck__"), hasattr(int, "__instancecheck__"))
@abc.ABC.register
class Q: pass
print(issubclass(Q, abc.ABC), isinstance([], collections.abc.Sequence), isinstance({}.keys(), collections.abc.Set), isinstance(R(), collections.abc.Iterable))
