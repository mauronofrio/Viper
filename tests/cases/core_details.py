class A(str):
    __str__ = str.__str__
    __format__ = str.__format__
class B(A):
    def __str__(self): return "own"
class C(str):
    __format__ = str.__format__
    def __str__(self): return "own"
for k in (B, C):
    b = k("x"); print(f"{b}", format(b), b.__format__(""), str.__format__(b, ""), k.__format__(b, ""), str.format("{}", b), object.__format__(b, ""), f"{b:>4}")
class D(int):
    __format__ = int.__format__
    def __str__(self): return "own"
b = D(3); print(f"{b}", format(b), b.__format__(""), int.__format__(b, ""), object.__format__(b, ""))
class E(float):
    __format__ = float.__format__
    def __str__(self): return "own"
b = E(3); print(f"{b}", format(b), float.__format__(b, ""))
import enum, sys, types, array, weakref, functools
def t(n, f):
    try: print(n, repr(f()))
    except BaseException as e: print(n, type(e).__name__, e)
class I(enum.IntEnum):
    FIRST = 1
    def __str__(self): return self.name
class S(enum.StrEnum):
    FIRST = "first"
    def __str__(self): return self.name
class F(enum.IntFlag):
    R = 4
    def __str__(self): return "R"
class M(int, enum.Enum):
    A = 1
class P(enum.IntEnum): A = 5
class X(float, enum.ReprEnum):
    A = 4.4
    def __str__(self): return "x"
class Fm(enum.IntEnum):
    A = 3
    def __format__(self, s): return "fmt:" + s
for v in (I.FIRST, S.FIRST, F.R, M.A, P.A, X.A, Fm.A): t(type(v).__name__, lambda: (f"{v}", format(v), "{}".format(v), "%s" % v, str(v), f"{v!r}"))
t("spec", lambda: (f"{I.FIRST:>8}", f"{P.A:03d}", f"{M.A:>4}", f"{X.A:.2f}"))
class St(str):
    def __str__(self): return "own"
class In(int):
    def __str__(self): return "own"
t("sub", lambda: (f"{St('a')}", format(St("a")), "{}".format(St("a")), f"{In(3)}", format(In(3)), "%s" % In(3), f"{In(3):d}"))
a = array.array("i", [1, 2]); r = weakref.ref(a); print(r() is a); del a; print(r())
class SS(set): pass
class FS(frozenset): pass
s = SS(); s.add(FS([1])); print(s)
class H:
    n = 0
    def __hash__(self): H.n += 1; return 5
    def __eq__(self, o): return self is o
@functools.lru_cache(maxsize=3)
def lf(x): return 1
h = H(); lf(h); print(H.n); lf(h); print(H.n)
@functools.cache
def lc(x): return 1
h = H(); H.n = 0; lc(h); lc(h); print(H.n)
def outer(k):
    def f(a, b=2, *, c=3):
        "doc"
        return a + b + c + k + G
    return f
G = 100
f = outer(1000)
g = types.FunctionType(f.__code__, f.__globals__, "renamed", f.__defaults__, f.__closure__); g.__kwdefaults__ = f.__kwdefaults__
t("ft", lambda: (g(1), g.__name__, g.__qualname__, g is f, g.__defaults__, g(1, 1, c=1)))
g.x = 1; t("ft2", lambda: hasattr(f, "x"))
def plain(q, w=1): return q, w
p = types.FunctionType(plain.__code__, globals()); t("ft3", lambda: (p.__name__, p(1))); t("ft4", lambda: p(1, 2))
t("ft5", lambda: types.FunctionType(f.__code__, globals())); t("ft6", lambda: types.FunctionType(f.__code__, globals(), None, None, (1,))); t("ft7", lambda: types.FunctionType(3, {})); t("ft8", lambda: types.FunctionType()); t("ft9", lambda: types.FunctionType(plain.__code__, 3)); t("ft10", lambda: types.FunctionType(plain.__code__, {}, 3)); t("ft11", lambda: types.FunctionType(plain.__code__, {}, "a", 3))
o = sys.getswitchinterval(); sys.setswitchinterval(0.05); print(sys.getswitchinterval()); sys.setswitchinterval(o)
t("intern", lambda: sys.intern(St("a"))); t("flags", lambda: type(sys.flags)()); t("vi", lambda: type(sys.version_info)()); t("hi", lambda: type(sys.float_info)())
try: sys.exit(42)
except SystemExit as e: print(e.code, e.args)
for x in ((), None, 3, "a", (17, 23)):
    try: sys.exit(x)
    except SystemExit as e: print(repr(e.code), e.args)
def z(): 1 / 0
sys.tracebacklimit = 1
z()
