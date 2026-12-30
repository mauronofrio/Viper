# lru_cache with keywords: which calls are the same one, as cache_info() tells
from functools import cache, lru_cache

calls = []
def f(*a, **k): calls.append((a, k)); return len(calls)
for size in (None, 3, 0):
    calls.clear(); g = lru_cache(maxsize=size)(f)
    print([g(1), g(a=1), g(1, a=1), g(a=1), g(a=1, b=2), g(b=2, a=1), g(1, "a", 1), g(("a", 1)), g(), g(**{}), g(a=1.0), g(a=True), g(None, a=1), g(a=(1,)), g(a=1, b=2)], g.cache_info())
calls.clear(); g = lru_cache(typed=True)(f); print([g(a=1), g(a=1.0), g(a=1), g(1, b=1), g(1.0, b=1), g(1, b=1)], g.cache_info())
g = cache(f)
try: g(a=[])
except TypeError as e: print(e)
try: g([], a=1)
except TypeError as e: print(e)
print(g.cache_info(), calls[-1])
class K:
    def __init__(self, n): self.n = n
    @lru_cache(maxsize=2)
    def m(self, *, by=1): return self.n * by
k, j = K(2), K(3); print(k.m(by=2), k.m(by=2), j.m(by=2), k.m(), k.m(by=2), K.m.cache_info(), K.m.__wrapped__(j, by=5))
@lru_cache
def fib(n, *, step=1): return n if n < 2 else fib(n - step, step=step) + fib(n - 2, step=step)
print(fib(80, step=1), fib.cache_info()); fib.cache_clear(); print(fib.cache_info())
@lru_cache
def bad(x=0): raise ValueError(x)
for _ in range(2):
    try: bad(x=3)
    except ValueError as e: print(e, bad.cache_info())
try: fib(1, 2)
except TypeError as e: print(e)
print(sorted(vars(fib))); fib.tag = 1; print(fib.tag, "tag" in vars(fib), fib.__name__, fib.__wrapped__(1))
import weakref
print(weakref.ref(fib)() is fib, sorted(fib.cache_parameters().items()))
