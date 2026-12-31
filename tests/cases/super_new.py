"""super().__new__ in classes made from those of the language."""


def tried(f):
    try:
        return f()
    except Exception as e:
        return type(e).__name__, str(e)


class Markup(str):
    def __new__(cls, object="", encoding=None, errors="strict"):
        if hasattr(object, "__html__"):
            object = object.__html__()
        if encoding is None:
            return super().__new__(cls, object)
        return super().__new__(cls, object, encoding, errors)
    def __html__(self): return self


class More(Markup):
    def __new__(cls, *a, tag="t", **k):
        self = super().__new__(cls, *a, **k)
        self.tag = tag
        return self


class I(int):
    def __new__(cls, x=0, *a): return super().__new__(cls, x, *a)
class F(float):
    def __new__(cls, x): return super().__new__(cls, x)
class T(tuple):
    def __new__(cls, *a): return super().__new__(cls, a)
class FS(frozenset):
    def __new__(cls, *a): return super().__new__(cls, a)
class B(bytes):
    def __new__(cls, *a): return super().__new__(cls, *a)
class L(list):
    def __new__(cls, *a): return super().__new__(cls, *a)
class D(dict):
    def __new__(cls, *a, **k):
        print("new", a, k)
        return super().__new__(cls, *a, **k)
class C(complex):
    def __new__(cls, *a): return super().__new__(cls, *a)
class E(ValueError):
    def __new__(cls, *a): return super().__new__(cls, *a, "more")
class O:
    def __new__(cls, *a): return super().__new__(cls)
class Meta(type):
    def __new__(meta, name, bases, ns): return super().__new__(meta, name + "X", bases, ns)
class Mixin:
    def __new__(cls, *a):
        print("mixin", cls.__name__)
        return super().__new__(cls, *a)
class MI(Mixin, int): pass
class Abstract(str, Mixin): pass
class Odd(int):
    def __new__(cls, x): return super().__new__(int, x)
class Bad(int):
    def __new__(cls, x): return super().__new__(str, x)
class Not(int):
    def __new__(cls, x): return super().__new__(5, x)
class None_(int):
    def __new__(cls, x): return super().__new__()


for x in (Markup("a"), Markup(Markup("<b>")), Markup(b"\xc3\xa9", "utf-8"), Markup(5), More("x", tag=3), I(5), I("ff", 16), F("1.5"), T(1, 2), FS(1), B(b"x"), B("é", "utf8"), L([1]), D([(1, 2)], a=3), C(1, 2), E(1), type(O(1)), Meta("N", (), {}), MI(7), Abstract("z"), Odd(4)):
    print(type(x).__name__, x if not isinstance(x, BaseException) else x.args)
print(More("x").tag, tried(lambda: Bad(1)), tried(lambda: Not(1)), tried(lambda: None_(1)), tried(lambda: Markup(b"\xff", "utf-8")), tried(lambda: I("z")), tried(lambda: F("z")))
print([hasattr(x, n) for x in ("s", 1, [], Markup("m"), I(1), O()) for n in ("__html__", "__len__", "__index__", "upper", "__add__", "tag")])
