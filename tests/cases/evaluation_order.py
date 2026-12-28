# Order of evaluation, names that come and go, builtins and globals replaced by the program.
log = []
def t(n, v=None): log.append(n); return v
def flush(): print(*log); log.clear()


def aug():
    x = 1
    def f():
        nonlocal x
        x = 10
        return 5
    x += f()
    return x
print(aug())
y = 1
def g(): global y; y = 100; return 5
def h(): global y; y += g(); return y
print(h())
y = 1; y += g(); print(y)
y = 1; print(y + g(), y); y = 1; print([y, g(), y], (y, g()), {"a": y}, f"{y}{g()}")
class O: pass
o = O(); o.a = [1, 2, 3]; o.i = 0
def move(): o.a = [10, 20, 30]; o.i = 2; return 7
o.a[o.i] += move(); print(o.a)
t(1, [0])[t(2, 0)] = t(3, 5); flush()
t(1, [1])[t(2, 0)] += t(3, 5); flush()
t(1, o).z = t(2, 5); flush()
t(1, lambda *a, **k: t("call"))(t(2), *t(3, [1]), k=t(4), **t(5, {})); flush()
d = {t("k1"): t("v1"), **t("d", {}), t("k2"): t("v2")}; flush()
a, b = t(1, [0]), t(2, 1); flush()
t("l", [0])[0], t("m", o).q = t("r", (1, 2)); flush()
print(t(1, 5) < t(2, 6) < t(3, 1) < t(4, 0)); flush()
print(t(1, 1) if t(2, 0) else t(3, 3)); flush()
x = 1
def local():
    x = 1
    return x + [x := 5, x][0] + x
print(local())
def params(a, b): return a + [a := 9][0] + a + b
print(params(1, 2))


class M:
    @property
    def f(self): t("lookup"); return lambda *a: t("call")
m = M(); m.f(t("arg")); flush()
class NoF: pass
try: NoF().missing(t("arg"))
except AttributeError as e: print(e)
flush()
try: undefined_function(t("arg"))
except NameError as e: print(e)
flush()
try: None(t("arg"))
except TypeError as e: print(e)
flush()


def exc_name(kind):
    try:
        for i in range(2):
            try: raise ValueError(i)
            except ValueError as e:
                if kind == 0: break
                if kind == 1: continue
                if kind == 2: raise KeyError
                if kind == 3: del e
                if kind == 4: e = 5
    except KeyError: pass
    try: return e
    except UnboundLocalError as u: return str(u)
print([exc_name(k) for k in range(5)])
def exc_ret():
    try: 1 / 0
    except ZeroDivisionError as e: return lambda: e
try: exc_ret()()
except NameError as e: print(e)
try: 1 / 0
except ZeroDivisionError as err: pass
try: err
except NameError as e: print(e)


def unbound(n):
    if n > 5: v = 1
    if n == 0: return v
    if n == 1: return [v]
    if n == 2: return v.x
    if n == 3: v += 1
    if n == 4: del v
    if n == -1: return f"{v}"
    if n == -2: return (lambda: v)()
    if n == -3: return v()
    if n == -4: return v if v else 0
    if n == -5: return v, 1
    if n == -6: return {v: 1}
    if n == -7:
        for q in v: pass
    if n == -8: print(v)
    if n == -9: w = v; return w
    if n == -10: raise v
    if n == -11: return v is None
    if n == -12: return not v
    if n == -13: return n == v
    if n == -14: return [*v]
    if n == -15: return dict(**v)
    if n == -16: v[0] = 1
    if n == -17: v.a = 1
    if n == -18: return 3 < n < v
    if n == -19:
        with v: pass
    if n == -20: return isinstance(v, int)
    if n == -21: assert v
    if n == -22: return [i for i in v]
    if n == -23: return (yy := v)
    if n == -24: del v[0]
    if n == -25: return -v
    if n == -26: return "a" if n else v
    return "fine"
for n in range(4, -27, -1):
    try: r = unbound(n)
    except NameError as e: r = f"{type(e).__name__}: {e}"
    print(n, r)


def fact(n): return 1 if n < 2 else n * fact(n - 1)
old = fact
def fact(n): return "new"
print(old(3))
def helper(): return 1
def use(): return helper()
print(use()); helper = lambda: 2; print(use())
import builtins
def ln(v): return len(v)
print(ln([1])); keep = builtins.len; builtins.len = lambda v: "patched"; print(ln([1])); builtins.len = keep
def sh():
    r = []
    for len in (sum, max): r.append(len([1, 2]))
    return r
print(sh())
print(ln([1, 2])); globals()["len"] = lambda v: "global"; print(ln([1])); del globals()["len"]; print(ln([1]))
def pr(): print("hidden")
real = print
print = lambda *a: real("mine", *a); pr(); print = real
class int2(int): pass
def conv(v): return int(v)
int_ = int; int = lambda v: "int!"; real(conv("5")); int = int_; real(conv("5"))
def ranger(): return [i for i in range(3)], [j for j in map(str, range(2))]
real(ranger()); range_ = range; range = lambda n: [n]; real(ranger()); range = range_
def isi(v): return isinstance(v, str)
real(isi("a")); isinstance_ = isinstance; isinstance = lambda *a: "is"; real(isi("a")); isinstance = isinstance_


def inclass():
    q = "local"
    class C:
        q = q
        r = [q for _ in range(1)]
    return C.q, C.r
try: real(inclass())
except NameError as e: real(type(e).__name__, e)
q = "global"
class D:
    q = q
    def m(self): return q
real(D.q, D().m())
def cl2():
    w = 1
    class C:
        if False: w = 5
        z = w
    return C.z
try: real(cl2())
except NameError as e: real(e)
w = "gw"
real(cl2())


class A:
    def __init__(self, n): self.n = n
    def __lt__(self, o): return [] if self.n == 0 else ["lt", self.n]
    def __eq__(self, o): return "eq"
    def __contains__(self, o): return 5
    __hash__ = None
real(A(1) < A(2), A(1) < A(2) < A(3), A(0) < A(1) < A(2), A(0) == 1 == 2, 1 in A(1) == "eq", A(1) == 1 != 5)
if not (A(0) < A(1) < A(2)): real("falsy")


def cs(v):
    a = b = "unset"
    match v:
        case [a, 5]: return "first", a, b
        case {"k": a, "z": 3}: return "map", a, b
        case (1 | 2) as b: return "or", a, b
        case [a, b] if b > 10: return "guard", a, b
        case str(a) if a == "x": return "str", a, b
        case _: return "none", a, b
real(cs([1, 5]), cs([1, 6]), cs([1, 60]), cs({"k": 1}), cs({"k": 1, "z": 3}), cs(2), cs("y"), cs("x"))
class I(int): pass
def ck(v):
    match v:
        case bool(z): return "bool", z
        case int(z): return "int", z
        case str(z) | bytes(z): return "text", z
        case float(): return "float"
        case [int(), *rest]: return rest
        case dict(z): return "dict", z
        case None: return "None"
    return "no"
real(ck(I(5)), ck(True), ck(b"a"), ck(1.5), ck([1, 2, 3]), ck({}), ck(None), ck(ck))


class CM:
    def __enter__(self): return self
    def __exit__(self, t_, v, tb): real(t_ and t_.__name__, v, type(tb).__name__, tb and tb.tb_lineno > 0); return True
with CM(): pass
with CM(): raise ValueError("x")
with CM(): 1 / 0


# := in places that may not run
def wal(k):
    if k == 0:
        if 1 > 2 > (u := 3): pass
    if k == 1: [u := 1 for _ in ()]
    if k == 2: [0 for _ in (1,) if False and (u := 1)]
    if k == 3: {(u := 1): 0 for _ in ()}
    if k == 4: r = 1 > 2 > (u := 3)
    if k == 5: r = 0 and (u := 1)
    if k == 6: r = (u := 1) if 0 else 2
    if k == 7: r = 1 < 2 < (u := 3)
    if k == 8: [u := i for i in range(3)]
    return u
def wal2():
    if 1 > 2 > (u := 3): pass
    return u
def wal3():
    [u := 1 for _ in ()]
    return u
def wal4():
    [0 for _ in () if (u := 1)]
    return u
def wal5():
    r = 1 > 2 > (u := 3)
    return u
def wal6():
    a = [i for i in (1, 2) if (u := i)]
    return u, a
def two():
    try: aa + bb
    except UnboundLocalError as e: return str(e)
    aa = bb = 1
for f in [lambda k=k: wal(k) for k in range(9)] + [wal2, wal3, wal4, wal5, wal6, two]:
    try: real(f())
    except UnboundLocalError as e: real(e)
