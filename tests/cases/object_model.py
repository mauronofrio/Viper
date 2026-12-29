import copyreg
import pickle
import re


def show(f, *a, **k):
    try: print(f(*a, **k))
    except Exception as e: print(type(e).__name__, e)


# pickling of subclasses of the built-in types, with every protocol
class MyList(list): pass
class MyDict(dict): pass
class MyInt(int): pass
class MyStr(str): pass
class MySet(set): pass
class MyTuple(tuple): pass
class MyFloat(float): pass


for p in range(6):
    out = []
    for x in (MyList([1, 2, 3]), MyDict(a=1), MyInt(5), MyStr("x"), MySet([1]), MyTuple((1, 2)), MyFloat(1.5)):
        x.foo = 42
        y = pickle.loads(pickle.dumps(x, p))
        out.append((type(y) is type(x), y == x, y.__dict__))
    print(p, out)
for copy_reg in (0xf0, 0xfff0, 0xabcdef):
    copyreg.add_extension(__name__, "MyList", copy_reg)
    x = pickle.dumps(MyList([1, 2, 3]), 2)
    print(len(x), pickle.loads(x), type(pickle.loads(x)).__name__)
    copyreg.remove_extension(__name__, "MyList", copy_reg)
x = MyList()
class Holder: pass
h = Holder()
h.items = x
x.append(h)
for p in range(6):
    y = pickle.loads(pickle.dumps(x, p))
    print(len(y), type(y[0]).__name__, y[0].items is y)
u = "<\\u>\\\u1234\n\U0001f600\0\x1a\r"
print([pickle.loads(pickle.dumps(u, p)) == u for p in range(6)], pickle.dumps(u, 0))


# right operands of a subclass come first
class I(int):
    def __repr__(self): return "I(%s)" % int(self)
    def __add__(self, o): return I(int(self) + int(o))
    __radd__ = __add__
    def __pow__(self, o, mod=None): return I(pow(int(self), int(o)) if mod is None else pow(int(self), int(o), int(mod)))
    def __rpow__(self, o, mod=None): return I(pow(int(o), int(self), mod))


print(repr(I(1) + I(2)), repr(I(1) + 2), repr(1 + I(2)), repr(I(2) ** I(3)), repr(2 ** I(3)), repr(I(2) ** 3), repr(pow(I(2), I(3), I(5))))


class B(int):
    def __floordiv__(self, o): return "B.__floordiv__"
    def __rfloordiv__(self, o): return "B.__rfloordiv__"
class C(object):
    def __floordiv__(self, o): return "C.__floordiv__"
    def __rfloordiv__(self, o): return "C.__rfloordiv__"
class D(C):
    def __floordiv__(self, o): return "D.__floordiv__"
    def __rfloordiv__(self, o): return "D.__rfloordiv__"
class E(C): pass


print(B(1) // 1, 1 // B(1), C() // 1, 1 // C(), C() // D(), D() // C(), C() // E(), E() // C(), E() // 1, 1 // E())


# special methods are looked up in the class
class Special:
    def __getattr__(self, n): raise ZeroDivisionError(n)
show(len, Special())
print(bool(Special()))


# layout conflicts, bases that are not allowed
for bases in ((list, dict), (int, str), (type(re), str), (bool,), (type(None),), (range,), (type(lambda: 0),), (type(len),), (slice,), (type(NotImplemented),), (type(...),)):
    show(lambda: type("X", bases, {}))
class S1: __slots__ = ("a",)
class S2: __slots__ = ("b",)
show(lambda: type("X", (S1, S2), {}))
for s in (["1"], ["foo bar"], ["foo\0bar"], [1], ["\x80"], ["__dict__", "__dict__"], [""]):
    show(lambda: type("X", (), {"__slots__": s}))


# proxies: __class__ says what the object stands for
class Proxy:
    def __init__(self, o): self.__o = o
    def __getattribute__(self, n): return getattr(object.__getattribute__(self, "_Proxy__o"), n) if not n.startswith("_Proxy__") else object.__getattribute__(self, n)
print(isinstance(Proxy(5), int), isinstance(Proxy(C()), C), isinstance(Proxy([]), list))


# methods from functions that are not in a class, and class and static methods with attributes
class M:
    @staticmethod
    def s(): pass
    @classmethod
    def c(cls): return cls
sm = M.__dict__["s"]
sm.x = 5
print(sm.x, sm.__dict__, M.__dict__["c"].__get__(None, M)() is M, M.__dict__["c"].__get__(M())() is M)
show(classmethod, M.c, kw=1)
print("x" in type("Q", (), {"x": 1}).__dict__)
show(setattr, M(), "__dict__", None)
show(setattr, M(), "__class__", 5)
show(setattr, [], "__class__", list)
def rec():
    class A: pass
    A.__call__ = A()
    try: A()()
    except RecursionError: return "RecursionError"
print(rec())
class Dir:
    def __init__(self): self.b, self.a = 1, 2
print([n for n in dir(Dir()) if n[0] != "_"], "__annotations__" in dir(Dir()))
print([pickle._loads(pickle._dumps(("", ""), p)) for p in range(6)])
print(list.__new__.__reduce__(), pickle.loads(pickle.dumps(complex.__new__))(complex, 1))


# the name of a class is not what its body calls __name__
class Named:
    __name__ = "for the instances"
    def __init__(self): pass
class Named2(Named):
    @property
    def __name__(self): return "computed"
class Meta(type):
    @property
    def __name__(cls): return "from the metaclass"
class Named3(metaclass=Meta): __qualname__ = "other"
print(Named.__name__, Named().__name__, Named2.__name__, Named2().__name__, Named3.__name__, Named3.__qualname__)
