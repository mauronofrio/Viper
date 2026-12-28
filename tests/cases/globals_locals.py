import math, sys
a = 1
def f(x, *r, k=2):
    y = x + 1
    print(locals(), "{x} {y}".format(**locals()), sorted(vars()), dir())
    if y > 100: z = 1
    def inner(): return x, sorted(locals())
    print(inner(), [locals() for i in range(1)] and 1)
f(1); f(1, 2, k=3)
g = globals(); print(g["a"], g.get("a"), g.get("nope"), "f" in g, "nope" in g, g is not None, type(g).__name__)
g["b"] = 5; print(b, globals()["b"]); globals()["a"] = 7; print(a); globals().update(c=1, a=8); print(a, c); g.update({"d1": 3}); print(d1)
for i in range(3): globals()[f"v{i}"] = i * i
print(v0, v1, v2, [k for k in globals() if k.startswith("v")], [k for k, v in globals().items() if v == 4])
def h(name): return globals()[name]
print(h("f") is f, h("math") is math); del globals()["b"]
try: b
except NameError as e: print(e)
try: globals()["zz"]
except KeyError as e: print(repr(e))
def setg():
    global q
    q = 10
print("q" in globals()); setg(); print("q" in globals(), globals()["q"], globals().pop("q"), "q" in globals(), globals().setdefault("w", 4), w)
class K:
    p = 1
    print(sorted(k for k in locals() if not k.startswith("__")))
    def m(self): return sorted(locals())
print(K().m(), sys.modules["__main__"].__dict__["a"], vars(sys.modules[__name__])["a"], math.__dict__["pi"], vars(math)["pi"])
print([n for n in dir() if not n.startswith("__")]); print(__name__ in "__main__", globals()["__name__"], {**globals()}["a"], dict(globals())["a"], len(globals()) > 10)
def gen():
    n = 1; yield locals(); n = 2; yield locals()
print(list(gen()), (lambda s, t=1: locals())(5))
