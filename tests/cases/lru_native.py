# functools.lru_cache, whose usual path is in C++.
import functools, sys, threading
def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except Exception as e: print(type(e).__name__, e)
log = []
@functools.lru_cache(maxsize=3)
def f(*a, **k): "doc"; log.append((a, k)); return a, sorted(k.items())
for a in (1, 2, 1, 3, 4, 1, 2, "1", 1.0, True, None, (1,), 1): f(a)
print(log, f.cache_info()); log.clear()
f(1, 2); f(1, 2); f(1, b=2); f(b=2); f(1, b=2); f(); f(); print(log, f.cache_info(), f.cache_parameters()); show(f, []); show(f, {}, 1); show(f, x=[]); print(f.cache_info())
f.cache_clear(); print(f.cache_info(), f.__name__, f.__doc__, f.__wrapped__(5))
@functools.lru_cache(maxsize=None, typed=True)
def t(x, y=0): log.append((x, y)); return x
log.clear(); t(1); t(1.0); t(True); t(1); t(1, 0); t(x=1); t("a"); t("a"); print(log, t.cache_info())
@functools.lru_cache(maxsize=0)
def z(x): return x
z(1); z(1); print(z.cache_info())
@functools.cache
def fib(n): return n if n < 2 else fib(n - 1) + fib(n - 2)
print(fib(300), fib.cache_info())
@functools.lru_cache(maxsize=2)
def bad(x):
    if x == 1: raise ValueError("one")
    if x == 5: bad(5.5); bad(6); bad(7)
    return x
show(bad, 1); show(bad, 1); show(bad, 5); print(bad.cache_info()); show(bad); show(bad, 1, 2); show(bad, y=1)
class K:
    hashes = eqs = 0
    def __init__(s, v): s.v = v
    def __hash__(s): K.hashes += 1; return 1
    def __eq__(s, o): K.eqs += 1; return s.v == o.v
g = functools.lru_cache(maxsize=2)(lambda k: k.v); print(g(K(1)), g(K(2)), g(K(1)), g(K(3)), g(K(1)), g(K(2)), g.cache_info())
class C:
    def __init__(s, n): s.n = n
    @functools.lru_cache
    def m(s, a, b=1): return s.n, a, b
    @functools.lru_cache()
    @staticmethod
    def st(a): return a
    @classmethod
    @functools.lru_cache
    def cl(cls, a): return cls.__name__, a
c, d = C(1), C(2); print(c.m(1), c.m(1), d.m(1), c.m(1, b=1), C.m(c, 1), C.m.cache_info(), C.cl(1), c.cl(1), C.cl.__func__.cache_info() if hasattr(C.cl, "__func__") else 0)
class S(str): pass
class I(int): pass
s = functools.lru_cache()(lambda x: type(x).__name__); print(s("a"), s(S("a")), s(1), s(I(1)), s(1.0), s.cache_info())
print(type(f), callable(f), repr(f).split(" at ")[0], list(map(fib, [1, 2])), sorted([3, 1, 2], key=functools.cache(lambda x: -x)))
n = functools.lru_cache(maxsize=50)(lambda x: x * 2); bad_ = []
def many():
    for i in range(4000):
        if n(i % 90) != i % 90 * 2: bad_.append(i)
ts = [threading.Thread(target=many) for _ in range(4)]; [x.start() for x in ts]; [x.join() for x in ts]; i = n.cache_info(); print(bad_, i.currsize, i.hits + i.misses)
def h(a): "of h"
print(staticmethod(h).__dict__, list(vars(classmethod(h))) == list(staticmethod(h).__dict__))
