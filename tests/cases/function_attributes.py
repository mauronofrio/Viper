# What can be written in a function, partial objects, the order of the checks of a call, dir() of a metaclass.
import copy, dataclasses, collections, functools, inspect, pickle, types, warnings
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
def f(a, b=2, *, c=3): return a, b, c
for n, v in (("__name__", 7), ("__qualname__", 7), ("__globals__", 2), ("__closure__", ()), ("__builtins__", {}), ("__code__", 5), ("__defaults__", 5), ("__kwdefaults__", 5), ("__annotations__", 5), ("__type_params__", 5), ("__dict__", 5), ("__name__", "g"), ("__qualname__", "Q.g"), ("__annotations__", {"a": 1}), ("__type_params__", ()), ("__dict__", {"u": 1}), ("__defaults__", (8, 9)), ("__kwdefaults__", {"c": 0})):
    show(n, setattr, f, n, v)
print(f.__name__, f.__qualname__, f.__annotations__, f.__dict__, f.u, f())
for n in ("__name__", "__qualname__", "__globals__", "__closure__", "__code__", "__type_params__", "__dict__", "__defaults__", "__kwdefaults__", "__annotations__", "nope", "u"): show("del " + n, delattr, f, n)
print(f.__defaults__, f.__kwdefaults__, f.__annotations__, f.__dict__); show("call", f, 1); f.__annotations__ = None; print(f.__annotations__)
def g(a, /, b): pass
def h(a, /, **k): return a, k
for fn, a, k in ((lambda: 0, (1,), {"x": 1}), (g, (1, 2, 3), {"z": 1}), (g, (1, 2, 3), {"b": 1}), (g, (), {"a": 1, "b": 2}), (g, (1,), {"a": 1, "b": 2}), (g, (1, 2, 3), {}), (h, (), {"a": 1}), (h, (1,), {"a": 1})): show("call", fn, *a, **k)
def cap(*a, **k): return a, k
p = functools.partial(cap, 1, x=[2]); p.attr = []
for n in ("func", "args", "keywords"): show(n, setattr, p, n, ()); show(n, delattr, p, n)
print(p.__dict__, p(5, y=1), p.args, p.keywords); c = copy.copy(p); print(c.keywords is p.keywords, c.args is p.args, c.attr is p.attr); d = copy.deepcopy(p); print(d.keywords, d.keywords["x"] is p.keywords["x"], pickle.loads(pickle.dumps(functools.partial(max, 1))).args)
p.__setstate__((cap, (7,), dict(a=10), None)); print(p.__dict__, p(2, b=20)); show("state", p.__setstate__, (1, 2)); p.__setstate__((cap, (7,), None, {"q": 1})); print(p.q, p.keywords, functools.partial(p, 8).args, functools.partial(functools.partial(cap, 1), 8).args)
class PS(functools.partial): pass
q = PS(cap, 3, z=1); q.own = 1; print(q.__dict__, functools.partial(q, 4).func is q, q(1), inspect.ismethoddescriptor(p))
class K: m = functools.partial(cap, 1); s = staticmethod(functools.partial(cap, 2))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); print(K.m(3), K().s(4), len(w)); print(K().m(5), [(x.category.__name__, str(x.message)) for x in w])
dd = collections.defaultdict(list, a=1); print(hasattr(collections.defaultdict, "default_factory"), dd.default_factory, hasattr(dd, "__dict__")); dd.default_factory = int; print(dd["z"], dd); show("dd", setattr, dd, "other", 1); show("dd", collections.defaultdict, 5)
@dataclasses.dataclass
class R: d: collections.defaultdict
print(dataclasses.asdict(R(collections.defaultdict(list, k=[1]))), dataclasses.astuple(R(dd)))
class Meta(type):
    fish = "slap"
    def __dir__(cls): return ["fish", "BOOM", "__name__"]
    def __getattr__(cls, n):
        if n == "BOOM": return 42
        if n == "ham": return "spam"
        raise AttributeError(n)
class C(metaclass=Meta):
    @types.DynamicClassAttribute
    def ham(self): return "eggs"
print(dir(C), C.ham, C().ham, C.BOOM); show("C", getattr, C, "none"); print([tuple(x) for x in inspect.classify_class_attrs(C) if x.name in ("fish", "BOOM")], [x.defining_class.__name__ + str(x.object)[:5] for x in inspect.classify_class_attrs(C) if x.name == "ham"], inspect.getmembers(C)[:2])
@types.coroutine
def gc(): yield 1
print(inspect.isgeneratorfunction(gc), inspect.iscoroutinefunction(gc), inspect.isawaitable(gc()), inspect.isgenerator(gc()), inspect.iscoroutine(gc()))
class Ab(__import__("abc").ABC):
    @__import__("abc").abstractmethod
    def m(self): pass
print(inspect.isabstract(Ab), inspect.formatannotation(__import__("typing").List[int]))
