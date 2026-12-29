# inspect: signatures, parameters, the classification of attributes, static lookups.
import abc, functools, inspect, types, typing
from inspect import Parameter as P, Signature
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
def f(a, /, b: int, c="x", *args: str, d, e: "T" = 5, **kw) -> list[int]: "Doc of f"
class T: pass
sig = inspect.signature(f); print(sig, repr(sig)); print([(p.name, str(p.kind), p.kind.description, p.default is P.empty, p.annotation) for p in sig.parameters.values()])
print(repr(sig.parameters["c"]), hash(sig) == hash(inspect.signature(f)), sig == inspect.signature(f), type(sig.parameters).__name__, inspect.getfullargspec(f))
b = sig.bind(1, 2, 3, 4, 5, d=6, z=7); print(b, b.args, b.kwargs, b.arguments, b == sig.bind(1, 2, 3, 4, 5, d=6, z=7)); b = sig.bind_partial(1); b.apply_defaults(); print(b.arguments)
for a, k in (((), {}), ((1,), {}), ((1, 2), {}), ((1,), {"b": 2, "a": 3, "d": 1}), ((1, 2, 3), {"b": 1, "d": 1})): show("bind", sig.bind, *a, **k)
def g(x, y): pass
for a, k in (((1, 2, 3), {}), ((1,), {"z": 1}), ((1, 2), {"y": 1}), ((1,), {})): show("bind", inspect.signature(g).bind, *a, **k)
for n, k, o in (("1a", P.POSITIONAL_ONLY, {}), ("a", 9, {}), ("a", "123", {}), (5, P.KEYWORD_ONLY, {}), ("if", P.KEYWORD_ONLY, {}), ("a", P.VAR_KEYWORD, {"default": 1}), (".0", P.POSITIONAL_ONLY, {}), ("a", P.KEYWORD_ONLY, {"default": 1, "annotation": int})): show("param", lambda: P(n, k, **o))
p = P("a", P.KEYWORD_ONLY, default=1); print(p.replace(name="b", default=P.empty), p.replace(annotation=str), p == P("a", P.KEYWORD_ONLY, default=1), p.__slots__); show("set", setattr, p, "name", 1); show("replace", p.replace, name=int)
A, B = P("a", P.POSITIONAL_ONLY), P("b", P.KEYWORD_ONLY); show("sig", Signature, [B, A]); show("sig", Signature, [A, A]); show("sig", Signature, [P("a", P.POSITIONAL_ONLY, default=1), P("b", P.POSITIONAL_ONLY)]); print(Signature([A, B], return_annotation=3), Signature([A, B]).replace(return_annotation=int))
class C:
    "Doc of C"
    data = 1
    def __init__(self, x, *, y=1): pass
    def m(self, a, b=2): "Doc of m"
    @classmethod
    def cm(cls, a): pass
    @staticmethod
    def sm(a): pass
    @property
    def pr(self): return 1
    part = functools.partialmethod(m, 1)
    def __call__(self, q): pass
class D(C):
    def m(self, a, b=2): pass
class M(type):
    def __call__(cls, *args, meta=1): return super().__call__(*args)
class E(metaclass=M): pass
class N:
    def __new__(cls, u, v): return super().__new__(cls)
for n, o in dict(C=C, m=C.m, bm=C(1).m, cm=C.cm, sm=C.sm, inst=C(1), part=C.part, bpart=C(1).part, D=D, E=E, N=N, T=T, p1=functools.partial(f, 1, d=2), p2=functools.partial(g, y=1), p3=functools.partial(g, 1, 2), lam=lambda *a, k: 0, five=5).items(): show(n, inspect.signature, o)
def deco(fn):
    @functools.wraps(fn)
    def inner(*args, **kw): pass
    return inner
w = deco(g); print(inspect.signature(w), inspect.signature(w, follow_wrapped=False), inspect.getfullargspec(w).varargs, inspect.unwrap(w) is g)
w.__signature__ = 5; show("own", inspect.signature, w); w.__signature__ = lambda: sig; show("own", inspect.signature, w); w.__signature__ = None; show("own", inspect.signature, w)
def h(a: "int", b: "T", *, c: "list[T]"): pass
print(inspect.signature(h), inspect.signature(h, eval_str=True)); show("eval", inspect.signature, h, eval_str=True, globals={}); print(inspect.get_annotations(h, eval_str=True), inspect.get_annotations(functools.partial(h))); show("ann", inspect.get_annotations, 5); show("ann", inspect.get_annotations, h, globals={})
for k in (C, D): print([tuple(x)[:2] + (x.defining_class.__name__,) for x in inspect.classify_class_attrs(k) if x.name[:2] != "__"])
print(inspect.getdoc(D.m), inspect.getdoc(D(1).m), inspect.getdoc(D), inspect.getdoc(f), inspect.getdoc(D.pr)); print(inspect.isgeneratorfunction(functools.partial(f)), inspect.iscoroutinefunction(inspect.markcoroutinefunction(lambda: 0)))
class Desc:
    def __get__(self, o, t): return "got"
class Data(Desc):
    def __set__(self, o, v): pass
class X:
    s = Desc(); t = Data(); __slots__ = ("sl", "__dict__")
    def __getattr__(self, n): return "dynamic"
    def __getattribute__(self, n): return "trap"
x = X(); d = object.__getattribute__(x, "__dict__"); d["s"] = 1; d["t"] = 2
for n in ("s", "t", "nope", "sl"): show(n, lambda: str(inspect.getattr_static(x, n)).split(" object at")[0]); show(n, lambda: str(inspect.getattr_static(X, n, "none")).split(" object at")[0])
class Meta(type): __dict__ = property(lambda s: {"a": 1}); z = 5
class Y(metaclass=Meta): y = 1
show("a", inspect.getattr_static, Y, "a"); show("y", inspect.getattr_static, Y, "y", "none"); show("z", inspect.getattr_static, Y, "z", "none"); show("mod", inspect.getattr_static, types, "nope")
print(*(p.__name__ + str([int(p(o)) for o in (Desc(), Data(), f, C.pr, C.__dict__["cm"], C(1).m, C, X.sl)]) for p in (inspect.ismethoddescriptor, inspect.isdatadescriptor, inspect.isroutine, inspect.isfunction, inspect.ismethod, inspect.ismemberdescriptor)))
def closed(q: int = 1, *, r=2) -> str:
    "Documented"
    return x
closed.__code__, closed.__closure__, closed.__annotations__, closed.__kwdefaults__; closed.__module__ = "m"; closed.mine = 1; closed.__name__ = "other"
print(closed.__dict__, vars(closed), closed.__module__, closed.__name__, closed.__qualname__, closed.__annotations__)
del closed.__doc__, closed.__annotations__; print(closed.__doc__, closed.__annotations__, closed.__dict__); closed.__dict__["more"] = 2; print(closed.more, sorted(n for n in dir(closed) if n[:2] != "__"))
for v in (lambda: closed.__get__(5, int).__self__, lambda: type(closed).__get__(closed, 5).__self__, lambda: type(closed).__get__(closed, None, int) is closed): show("get", v)
