def g(a, b=1, *, k=3): pass
def func(*args, __w=None, **kw): return args, kw
func.__defaults__ = g.__defaults__
print(func.__defaults__)
func.__kwdefaults__.update(g.__kwdefaults__); print(func.__kwdefaults__)
func.__kwdefaults__["z"] = 5; print(sorted(func.__kwdefaults__))
func.__self__ = func; func.__wrapped__ = g; func.x = 1
print(func.__self__ is func, func.__dict__["__self__"] is func, hasattr(g, "__self__"), func.__wrapped__ is g)
print(func(1, 2, c=3))
def h(*, a, b=2): return a, b
d = h.__kwdefaults__; d["a"] = 7; print(h(), h.__kwdefaults__ is d); del d["b"]
try: h()
except TypeError as e: print(e)
h.__kwdefaults__ = {"b": 9, "zz": 1}; print(h(a=1), h.__kwdefaults__)
h.__kwdefaults__ = None; print(h.__kwdefaults__)
def two(a, b): return a, b
two.__defaults__ = (1, 2, 3); print(two.__defaults__, two())
