class A:
    k = 1
    def __init__(self): self.x = 1; self.log = []
    def __getattribute__(self, n):
        if n.startswith("v_"): return "virtual " + n
        if n == "hidden": raise AttributeError("no " + n)
        r = object.__getattribute__(self, n)
        return r + 100 if isinstance(r, int) else r
    def m(self): return self.x
    @property
    def p(self): return self.x + 1
class B(A):
    def __getattr__(self, n): return "fallback " + n
a, b = A(), B(); print(a.x, a.k, a.v_a, a.m(), a.p, hasattr(a, "hidden"), hasattr(a, "x"), getattr(a, "zz", "dflt"))
try: a.hidden
except AttributeError as e: print(e)
print(b.x, b.hidden, b.nope, b.v_q, b.m()); b.x = 5; b.x += 1; print(b.x, vars(b)["x"])
class C:
    def __getattribute__(self, n): return super().__getattribute__(n) if n != "f" else (lambda *a: a)
    def g(self): return "g"
print(C().f(1, 2), C().g(), str(C())[:10])
