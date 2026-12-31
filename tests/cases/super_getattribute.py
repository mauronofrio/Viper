"""super().__getattribute__ in classes that watch over their attributes, and the errors for names that are not there."""


def tried(f, *a):
    try:
        return f(*a)
    except AttributeError as e:
        return type(e).__name__, str(e), e.name, type(e.obj).__name__


class Base:
    shared = "base"
    @property
    def prop(self): return "prop", self.__dict__.get("x")
    @property
    def broken(self): raise AttributeError("from the property")
    def method(self): return "method"


class Watch(Base):
    seen = []
    def __init__(self): self.x = 1
    def __getattribute__(self, name):
        Watch.seen.append(name)
        return super().__getattribute__(name)


class Asked(Watch):
    def __getattr__(self, name):
        if name.startswith("no"):
            raise AttributeError(f"asked for {name}")
        return "made " + name


class Between(Base):
    def __getattribute__(self, name): return "between", super().__getattribute__(name)


class Last(Between):
    def __getattribute__(self, name): return "last", super().__getattribute__(name)


class L(list):
    def __getattribute__(self, name): return super().__getattribute__(name)


class Lazy:
    _wrapped = None
    def __getattribute__(self, name):
        if name == "_wrapped":
            return super().__getattribute__(name)
        value = super().__getattribute__(name)
        if not getattr(value, "_mask", True):
            raise AttributeError
        return value
    def __getattr__(self, name): return "wrapped", name
    def hidden(self): return "never"
    hidden._mask = False


for c in (Watch, Asked):
    o = c()
    print(o.x, o.shared, o.prop, o.method(), tried(getattr, o, "broken"), tried(getattr, o, "none"), tried(getattr, o, "other"), getattr(o, "gone", 5), hasattr(o, "gone"), hasattr(o, "nope"), o.__class__.__name__, o.__dict__)
    o.y = 2
    del o.x
    print(o.y, tried(lambda: o.x), Watch.seen)
    Watch.seen.clear()
print(Last().shared, tried(lambda: Last().nothing), Last().method[1][1]())
l = L([3, 1])
l.sort(); l.append(9)
print(l, tried(lambda: l.none), l.__len__())
z = Lazy()
print(z.hidden, z.other, z._wrapped, z.__class__)
z.other = 3
print(z.other)
for bad in (1, None, b"x"):
    try:
        super(Watch, Watch()).__getattribute__(bad)
    except TypeError as e:
        print(e)
print(tried(super(Watch, Watch()).__getattribute__, "x"), tried(super(Watch, Watch()).__getattribute__, "none"), object.__getattribute__(Asked(), "x"), tried(object.__getattribute__, Asked(), "none"))


class NoGet: __slots__ = ("a",)


import math
n = NoGet()
print(tried(lambda: n.a), tried(lambda: n.b), tried(lambda: NoGet.c), tried(lambda: math.none), tried(lambda: (1).none), tried(lambda: "".none), tried(lambda: tried.none), tried(lambda: None.x), tried(lambda: Base().prop.none))
try:
    try:
        n.zzz
    finally:
        print("finally")
except AttributeError as e:
    print(e.__traceback__.tb_lineno, e.__traceback__.tb_next, e.__context__)
