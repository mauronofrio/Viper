class M(type):
    @property
    def tag(cls): return "meta " + cls.__name__
class K:
    __bases__ = property(lambda s: "inst bases")
    __name__ = property(lambda s: "inst name")
    __mro__ = 5
    __basicsize__ = 7
    __base__ = 8
    __flags__ = 9
class L(K): pass
print(K.__bases__, K.__name__, K.__mro__, K().__bases__, K().__name__, K().__mro__, L.__bases__, L.__name__, L().__name__, L.__base__, K().__base__, K().__flags__, isinstance(K.__basicsize__, int))
print([type(K.__dict__[n]).__name__ for n in ("__bases__", "__name__", "__mro__")], isinstance(L(), K), issubclass(L, K), L.mro())
class W(K, metaclass=M): __qualname__ = "Q.W"; tag = 3
print(W.tag, W().tag, W.__qualname__, W.__name__, W.__bases__)
class Y:
    __slots__ = ("__name__", "__bases__")
    def __init__(self): self.__name__ = "n"; self.__bases__ = (1,)
y = Y(); print(y.__name__, y.__bases__, Y.__name__, Y.__bases__)
