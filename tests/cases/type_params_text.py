from __future__ import annotations
import inspect, functools, typing
def t(n, f, *a, **k):
    try: print(n, str(f(*a, **k))[:170])
    except BaseException as e: print(n, type(e).__name__, str(e)[:130])
def nested():
    class Eggs[T]:
        x: T
        def m[U](self, a: U, b: T) -> U: ...
    def gen[V](a: V, b: Eggs) -> V: ...
    return Eggs, gen
E, G = nested()
print(E.__annotations__, G.__annotations__, E.__type_params__, G.__type_params__, E.m.__type_params__)
t("h", lambda: typing.get_type_hints(E)); t("h2", lambda: typing.get_type_hints(G, localns={"Eggs": E}) == {"a": G.__type_params__[0], "b": E, "return": G.__type_params__[0]})
t("h3", lambda: inspect.get_annotations(G, eval_str=True, locals={"Eggs": E}))
t("cg", lambda: dict.__class_getitem__(int)); t("cg2", lambda: {}.__class_getitem__(int)); t("cg3", lambda: list.__class_getitem__((int, str)))
t("cl", lambda: sorted(a.name for a in inspect.classify_class_attrs(dict))[:9]); t("cl2", lambda: [(a.name, a.kind, a.defining_class.__name__) for a in inspect.classify_class_attrs(dict) if a.name in ("fromkeys", "__new__", "get", "__class_getitem__", "__doc__", "__hash__")])
def g(a, *b, k=1, **c):
    x = a + 1
    yield x
    y = x
    yield y
i = g(1, 2, 3, z=4)
t("gl", inspect.getgeneratorlocals, i); next(i); t("gl", inspect.getgeneratorlocals, i); list(i); t("gl", inspect.getgeneratorlocals, i); t("gl", inspect.getgeneratorlocals, 3)
async def co(p):
    q = 2
    return p
c = co(5); t("cl", inspect.getcoroutinelocals, c); c.close(); t("cl", inspect.getcoroutinelocals, c)
async def ag(p): yield p
t("al", inspect.getasyncgenlocals, ag(7)); t("al", inspect.getasyncgenlocals, 7)
class P:
    @functools.partialmethod
    def __call__(self): pass
class W:
    def __init__(self, a, b=2, *, c): pass
class N:
    def __new__(cls, x, /, *y): return object.__new__(cls)
class M(type):
    def __call__(cls, q): return 1
class K(metaclass=M): pass
class O:
    f = functools.partialmethod(lambda self, a, b: 1, 3); g = functools.partialmethod(lambda self, a, b: 1, b=3)
for x in (W, N, K, O.f, O.g, O().f, O().g, functools.partial(lambda a, b, *, c=1: 1, 1, c=3), W.__init__, W(1, c=2).__init__, object): t(getattr(x, "__name__", "?"), inspect.signature, x)
s = inspect.signature(W); t("b", s.bind, 1); t("b", s.bind, 1, c=2); t("bp", s.bind_partial, 1); t("r", s.replace, parameters=[]); t("e", lambda: s == inspect.signature(W)); t("hash", lambda: hash(s) == hash(inspect.signature(W)))
def ann(a: int, b: "x" = 1, *c: str) -> None: ...
t("ann", inspect.signature, ann); t("ev", lambda: inspect.signature(ann, eval_str=False).return_annotation); t("fmt", lambda: inspect.signature(ann).format(max_width=10))
