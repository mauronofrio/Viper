# The collector starts between any two operations: no call may take that for a recursion too deep
import copyreg
import functools
import pickle


class Length:
    __call__ = len


class Pair:
    def __init__(self, a): self.a = a
    def __reduce__(self): return Pair, ([self.a],)


@functools.lru_cache(maxsize=None)
def cached(x): return x.a


length, keep = Length(), []
for i in range(150000):
    keep.append([i])
    assert length([i]) == 1
print(len(keep))
keep.clear()
for i in range(60000): keep.append(cached(Pair([i])))
print(len(keep), cached.cache_info().misses)
keep.clear()
cached.cache_clear()
for i in range(300): keep.append(pickle.loads(pickle.dumps([Pair(k) for k in range(200)])))
print(len(keep), keep[-1][-1].a)

# and a real one is still found, as deep as before
class Again: pass
Again.__call__ = staticmethod(functools.partial(lambda: again()))
again = Again()
try: again()
except RecursionError: print("RecursionError")
@functools.lru_cache
def deep(n): return deep(n + 1)
try: deep(0)
except RecursionError: print("RecursionError")
x = []
for _ in range(100000): x = [x]
try: pickle.dumps(x)
except RecursionError: print("RecursionError")
while x: x = x.pop()
print(length([1, 2]), cached(Pair(3)))
