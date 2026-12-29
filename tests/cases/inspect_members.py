# inspect: getcallargs() with the errors of the call itself, getmembers() and getattr_static().
import inspect, types
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
def f0(): pass
def f1(a, b=1, *c, d, e=2, **g): pass
def f2(a, b, c): pass
def f3(a, b=1): pass
def f4(*, x, y, z=1): pass
def f5(a, *b): pass
for f, calls in ((f0, [((), {}), ((1,), {}), ((1, 2), {}), ((), {"x": 1})]), (f1, [((1,), {"d": 2}), ((1, 2, 3, 4), {"d": 5, "q": 6}), ((), {}), ((1,), {}), ((1,), {"a": 2, "d": 1})]), (f2, [((), {}), ((1,), {}), ((1, 2), {}), ((1, 2, 3, 4), {}), ((1,), {"c": 3, "b": 2}), ((1, 2), {"b": 2, "c": 3})]), (f3, [((), {}), ((1, 2, 3), {}), ((), {"b": 1})]), (f4, [((), {}), ((), {"x": 1}), ((1,), {"x": 1, "y": 2}), ((1, 2), {"x": 1, "y": 2, "z": 3}), ((), {"x": 1, "y": 2})]), (f5, [((), {}), ((), {"b": 1}), ((1, 2), {})])):
    for a, k in calls:
        show(f.__name__, inspect.getcallargs, f, *a, **k)
        try: f(*a, **k)
        except TypeError as e: print("   ", e)
class M(type):
    @property
    def of_meta(cls): return "meta"
class A(metaclass=M):
    kind = 1
    def m(self, x, y=2): pass
    @classmethod
    def c(cls, z): pass
    @staticmethod
    def s(w): pass
    @property
    def bad(self): raise AttributeError("bad")
    @types.DynamicClassAttribute
    def ham(self): return "eggs"
    def __getattr__(self, name):
        if name == "late": return 5
        raise AttributeError(name)
a = A()
r = inspect.getcallargs(a.m, 1); print(r["self"] is a, r["x"], r["y"]); print(inspect.getcallargs(A.c, 1)["cls"] is A, inspect.getcallargs(A.s, 1)); show("m", inspect.getcallargs, a.m); show("m", inspect.getcallargs, a.m, 1, 2, 3)
pub = lambda o, p=None: [(k, v) for k, v in inspect.getmembers(o, p) if not k.startswith("__")]
print([k for k, v in pub(A)], [k for k, v in pub(a)], [k for k, v in pub(a, inspect.ismethod)], [k for k, v in pub(A, inspect.isfunction)])
print([k for k, v in inspect.getmembers_static(a) if not k.startswith("__")], [type(v).__name__ for k, v in inspect.getmembers_static(A) if not k.startswith("__")])
class D:
    def __dir__(self): return ["attr", "attr", "nope"]
    attr = 1
print(inspect.getmembers(D()))
g = inspect.getattr_static
class Desc:
    def __get__(self, o, t): return "got"
class Data(Desc):
    def __set__(self, o, v): pass
class S:
    d, e = Desc(), Data()
    def __init__(self): self.__dict__["d"] = 1; self.__dict__["e"] = 2
    @property
    def __dict__(self): return {"never": 1}
class T:
    d, e = Desc(), Data()
    def __init__(self): vars(self)["d"] = 1; vars(self)["e"] = 2
t = T(); print(g(t, "d"), type(g(t, "e")).__name__, type(g(T, "d")).__name__, type(g(a, "bad")).__name__, g(a, "kind"), type(g(A, "of_meta")).__name__, g(a, "late", "no"))
show("missing", g, a, "late"); print(type(g(A, "__name__", 0)).__name__ != "x", g(5, "nope", None), type(g(5, "bit_length")).__name__)
print([(x.name, x.kind, x.defining_class.__name__) for x in inspect.classify_class_attrs(A) if not x.name.startswith("__") and x.name != "mro"])
print(sorted(n for n in ("getcallargs", "signature", "BufferFlags", "unwrap") if n in inspect.__all__))
