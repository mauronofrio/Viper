import inspect, sys
def f(a, /, b, c=3, *args, d, e=5, **kw):
    """Doc of f.

        indented
    """
    return a
def gen(): yield 1
class A:
    "class doc"
    x = 1
    def __init__(self, p, q=2): pass
    def m(self, z): "m doc"
    @staticmethod
    def s(k): pass
    @classmethod
    def c(cls, w=1): pass
    @property
    def pr(self): return 1
class B(A):
    def m(self, z): pass
for x in (f, gen, A, A.m, A(1).m, A.s, A.c, lambda *a: 0, lambda x, *, y=None: 0, B): print(inspect.signature(x))
s = inspect.signature(f)
for p in s.parameters.values(): print(p.name, p.kind, p.kind.name, p.default is inspect.Parameter.empty or p.default, p.annotation is inspect._empty, str(p))
print(list(s.parameters), s.return_annotation is inspect.Signature.empty)
b = s.bind(1, 2, d=4, z=9); print(b.arguments, b.args, b.kwargs); b.apply_defaults(); print(b.arguments)
for a, k in (((), {}), ((1, 2), {}), ((1,), {"a": 1, "d": 2}), ((1, 2, 3, 4, 5), {"d": 1})):
    try: print(s.bind(*a, **k).arguments)
    except TypeError as e: print(e)
try: inspect.signature(gen).bind(1)
except TypeError as e: print(e)
try: inspect.signature(gen).bind(q=1)
except TypeError as e: print(e)
print(inspect.getfullargspec(f))
print([t(x) for t in (inspect.isclass, inspect.isfunction, inspect.ismethod, inspect.isbuiltin, inspect.isroutine, inspect.ismodule, inspect.isgeneratorfunction, inspect.iscoroutinefunction) for x in (A, f, A(1).m, len, sys, gen)])
print(inspect.isgenerator(gen()), inspect.isgenerator(gen), inspect.isabstract(A), inspect.isdatadescriptor(A.pr))
print(inspect.cleandoc("  a\n    b\n      c\n\n"), repr(inspect.getdoc(f)), inspect.getdoc(A), inspect.getdoc(A(1).m))
print([n for n, v in inspect.getmembers(A(1)) if not n.startswith("_")], [n for n, v in inspect.getmembers(A, inspect.isfunction)], [c.__name__ for c in inspect.getmro(B)])
import functools
@functools.wraps(f)
def w(*a): return f(*a)
print(inspect.unwrap(w) is f, inspect.signature(w), inspect.signature(functools.partial(f, 1, c=9)))
print(str(s.replace(parameters=[p for p in s.parameters.values() if p.name != "b"])), inspect.Parameter("zz", inspect.Parameter.KEYWORD_ONLY, default=1), inspect.getattr_static(A, "x"))
