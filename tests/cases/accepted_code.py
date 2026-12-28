# Valid code that used to be refused, and small corners of classes, modules and mappings.
import builtins, collections, math, types


def show(name, f, *a, **k):
    try: r = repr(f(*a, **k))
    except Exception as e: r = f"{type(e).__name__}: {e}"
    print(name, r)
class Meta(type):
    def __new__(m, n, b, d, **kw): c = super().__new__(m, n, b, d); c.kw = kw; return c
    def __init__(c, n, b, d, **kw): pass
opts = {"metaclass": Meta, "x": 1}
class A(**opts, y=2): pass
print(type(A).__name__, A.kw)
class B(A, z=3, **{"w": 4}): pass
print(B.kw)
class P:
    def f(self): return "P.f"
class Q(P):
    g = lambda self: super().f()
    def f(self): return [super().f() for _ in range(1)] + [(lambda: super(Q, self).f())()]
    def h(self): return (lambda: super().f())()
print(Q().g(), Q().f()); show("super in lambda", Q().h)
print(-1e400, 1e400, -1e400 == -math.inf, repr(f"\ud800{1}"), {-1e400: 1})
class I(int): pass
class S(str): pass
class PT:
    __match_args__ = ("x", "y")
    def __init__(self, x, y): self.x, self.y = x, y
class Bad: __match_args__ = ["x"]
class Plain: pass
Int = int
def m(v):
    match v:
        case I(n): return "I", n
        case S(n): return "S", n
        case Int(n): return "Int", n
        case PT(0, y=q): return "PT", q
        case PT(a, b): return "PT2", a, b
print(m(I(3)), m(S("a")), m(4), m(PT(0, 1)), m(PT(1, 2)), m(2.5))
def m3(v):
    match v:
        case PT(a, b, c): return 1
def m4(v):
    match v:
        case Bad(a): return 1
def m5(v):
    match v:
        case Plain(a): return 1
def m6(v):
    x = 5
    match v:
        case x.real(): return 1
def m7(v):
    match v:
        case int(a, b): return 1
show("m3", m3, PT(1, 2)); show("m4", m4, Bad()); show("m5", m5, Plain()); show("m7", m7, 5)

mod = types.ModuleType("thing"); mod.a = 1; del mod.a; show("mod", lambda: mod.a)
def rm(): del mod.zz
show("del", rm)
def dd(): del math.nothing
show("del", dd)
d = {1: 2, 3: 4}
print(sorted(d.keys() | [7]), sorted(d.keys() & [1, 9]), sorted(d.keys() - iter([1])), sorted(d.keys() ^ (1, 8)), sorted(d.items() | {(5, 6)}), sorted([7] | d.keys()), [1, 2] & d.keys(), {1} | d.keys(), d.keys() <= {1, 3, 5}, d.keys() == {1, 3})
show("keys|5", lambda: d.keys() | 5); show("values|", lambda: d.values() | [1]); show("[]|{}", lambda: [1] | {1})
class Def(dict):
    def __missing__(self, k): return f"<{k}>"
class Map:
    def __getitem__(self, k): return k * 2
print("{a}{b!r}{b.real}".format_map(Def(a=1, b=2)), "{a} {zz}".format_map(Def(a=1)), "{x}".format_map(Map()), "{x[1]}".format_map({"x": [1, 2]}), "{x:{w}}".format_map(Def(x=1, w=5)))
show("format_map", "{q}".format_map, {}); show("format_map", "{}".format_map, {}); show("format_map", "{0}".format_map, {0: 1}); show("format_map", "{q}".format_map, 5); show("format_map", "x".format_map); show("fdd", "{q}".format_map, collections.defaultdict(int)); show("%", lambda: "%(a)s %(b)s" % Def(a=1)); show("%", lambda: "%(a)s" % Map())
print(collections.ChainMap({"a": 1}, {"b": 2}) | {"c": 3}, "{a}{b}".format_map(collections.ChainMap({"a": 1}, {"b": 2})))


# context managers
class NoExit:
    def __enter__(self): print("entered")
class NoEnter:
    def __exit__(self, *a): pass
def w(x):
    with x: pass
show("with", w, 5); show("with", w, NoExit()); show("with", w, NoEnter())
class Dyn:
    def __enter__(self): Dyn.__exit__ = lambda s, *a: print("new"); return self
    def __exit__(self, *a): print("old", a)
with Dyn(): pass
class Raises:
    def __enter__(self): return self
    def __exit__(self, t, v, tb): print(type(tb) is type(v.__traceback__), tb.tb_frame.f_code.co_name, tb.tb_next); return True
def body():
    with Raises(): raise KeyError(1)
body()

# replaced builtins
def size(x): return len(x)
keep = builtins.len
builtins.len = lambda x: -1
print(size([1]), [size(x) for x in ("a", "b")])
builtins.len = keep
builtins.shout = lambda s: s.upper()
print(shout("hi"), size("abc"))
del builtins.shout
try: shout("x")
except NameError as e: print(e)
def fib(n): return n if n < 2 else fib(n - 1) + fib(n - 2)
print(fib(10)); globals()["fib"] = lambda n: "gone"; print(fib(10))
def one(): return 1
def call_one(): return one()
import sys
setattr(sys.modules[__name__], "one", lambda: 2); print(call_one())
