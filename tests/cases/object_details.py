# isinstance with a class that lies, unset slots, what cannot be written in a property, __getnewargs__.
class FakeStr: __class__ = str
class P:
    @property
    def __class__(self): return dict
print(isinstance(FakeStr(), str), isinstance(P(), dict), isinstance(P(), (int, dict)), isinstance(P(), P), isinstance(P(), list), isinstance(FakeStr(), int))
class X: __slots__ = "a"
for f in (lambda: X().a, lambda: X.a.__get__(5)):
    try: f()
    except Exception as e: print(type(e).__name__, e)
try: del X().a
except AttributeError as e: print(e)
import types, typing
p = property(lambda s: 1)
for n in ("fget", "fset", "fdel"):
    try: setattr(p, n, 1)
    except AttributeError as e: print(e)
for f in (lambda: types.ModuleType(), lambda: object().__reduce_ex__(), lambda: object().__reduce_ex__("a"), lambda: isinstance(5, 5), lambda: isinstance(5, (int, 5)), lambda: isinstance(5, (str, 5))):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
class G:
    def __new__(cls, *a, **k): s = super().__new__(cls); s.a = a; return s
    def __getattr__(self, n):
        if n == "__getnewargs__": return lambda: (1, 2)
        raise AttributeError(n)
print(G().__reduce_ex__(2)[1][1:])
f = dict.__dict__["fromkeys"]; print(repr(f), f.__name__, f.__qualname__, f.__objclass__, f(dict, "ab"), f.__get__(None, dict)("a"), f.__get__({})("a"))
class D(dict): fk = f
print(type(D.fk("a")), D.__dict__["fk"] is f); g = str.__dict__["maketrans"]; print(g("a", "b"), g.__func__("a", "b"))
import types; print(isinstance(f, types.ClassMethodDescriptorType), types.ClassMethodDescriptorType)
