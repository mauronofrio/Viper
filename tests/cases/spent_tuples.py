"""The tuples of zip(), enumerate() and items() may be used again by the loop, but never when somebody else has them."""
import copy

kept = []
for t in zip([1, 2, 3], "abc"):
    kept.append(t)
print(kept, len({id(t) for t in kept}))
for t in zip([1, 2, 3], "abc"):
    if t[0] == 2:
        two = t
print(two, t)
print([t for t in enumerate("ab")], list(zip()), list(zip("ab", [1, 2], (3, 4), "cd", "ef", "gh")))
d = {"a": 1, "b": 2, "c": 3}
for t in d.items():
    if t[0] == "a":
        first = t
print(first, t)
for t in reversed(d.items()):
    last = t if t[0] == "c" else last
print(last, t)
for i, (a, b) in enumerate(zip("ab", "cd")):
    print(i, a, b)
for t in zip("ab", "cd"):
    t = t + (1,)
print(t)
s = set()
for t in enumerate("xyx"):
    s.add(t)
print(sorted(s))


class Gone:
    def __init__(self, n):
        self.n = n

    def __del__(self):
        print("gone", self.n)


def makes():
    for i in range(3):
        yield Gone(i)


for g, x in zip(makes(), "ab"):
    print("body", g.n, x)
del g
try:
    for t in zip([1, 2], [1], strict=True):
        print(t)
except ValueError as e:
    print(e, t)


class Bare:
    pass


class Getter:
    def __get__(self, o, c=None):
        return "got", o is not None


class Setter(Getter):
    def __set__(self, o, v):
        print("set", v)


class Marks(staticmethod):
    pass


class Holder:
    bare, getter, setter, marks = Bare(), Getter(), Setter(), Marks(lambda: "static")

    def __init__(self):
        super().__init__()


class Hides(Holder):
    @property
    def __class__(self):
        return int


for o in Holder(), Hides(), Holder(), copy.copy(Holder()):
    vars(o)
    print(type(o.bare).__name__, o.getter, o.setter, o.marks(), o.__class__.__name__)
    o.bare = 1
    o.setter = 2
    print(o.bare, o.setter, sorted(vars(o)))


class A:
    def __init__(self, k):
        if k:
            self.x = 1
        self.name = k
        self.__dict__ = dict(self.__dict__)


for k in 0, 1, 0, 1:
    a = A(k)
    a.y = 5
    print(a.name, a.y, hasattr(a, "x"))
    del a.name
    print(hasattr(a, "name"), a.y)


class E(Exception):
    def __init__(self, *a):
        super().__init__()


print(repr(E(1, 2)), E(1).args)


class S:
    __slots__ = ("a",)

    def __init__(self):
        super().__init__()


print(S().__class__, hasattr(S(), "a"))
try:
    class W:
        def __init__(self):
            super().__init__(1)
    W()
except TypeError as e:
    print(e)
