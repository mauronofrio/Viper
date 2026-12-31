"""What a class has in its __dict__ for the attributes and the weak references of its objects."""


class A:
    "doc"
    x = 1


class B(A):
    pass


class S:
    __slots__ = ("a",)


class T(S):
    __slots__ = ("__dict__",)


class P(A):
    @property
    def __dict__(self):
        return "mine"


d = vars(A)["__dict__"]
w = vars(A)["__weakref__"]
print(type(d).__name__, d.__name__, type(w).__name__, w.__name__, d.__objclass__, repr(d), repr(w))
print(sorted(vars(A)), len(vars(A)), sorted(k for k in dir(A) if not k.endswith("e__")))
print("__dict__" in vars(A), "__dict__" in vars(B), "__weakref__" in vars(B), "__dict__" in vars(S), "__dict__" in vars(T), "__weakref__" in vars(T), "__dict__" in vars(int))
a, b, p = A(), B(), P()
a.y, b.z, p.k = 2, 3, 4
print(d.__get__(a), d.__get__(b), d.__get__(p), p.__dict__, d.__get__(None, A) is d, d.__get__(a) is a.__dict__)
print(type.__dict__["__dict__"].__get__(A)["__dict__"] is d or type.__dict__["__dict__"].__get__(A)["__dict__"] == d)
d.__set__(a, {"q": 5})
print(a.q, vars(a))
try:
    d.__get__(5)
except TypeError as e:
    print(e)
try:
    d.__set__(a, 5)
except TypeError as e:
    print(e)
print(w.__get__(a))
C = type("C", (A,), dict(vars(A)))
c = C()
c.t = 1
print(c.t, C.x, {k: v for k, v in vars(A).items() if k[0] != "_"}, "__dict__" in dict(vars(A)))
print(A.__dict__.get("__dict__") == d, vars(A).keys() >= {"__dict__", "x"})
