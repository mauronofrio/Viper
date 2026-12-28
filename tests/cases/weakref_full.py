import weakref, gc
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
class A:
    def __init__(self, n): self.n = n
    def __repr__(self): return f"A({self.n})"
    def __eq__(self, o): return self.n == o.n
    def __hash__(self): return hash(self.n)
    def __len__(self): return self.n
    def __add__(self, o): return self.n + o
    def m(self): return "m", self.n
a = A(1); r = weakref.ref(a, lambda x: print("dead", x is r, x())); print(r(), r() is a, weakref.getweakrefcount(a), weakref.getweakrefs(a) == [r], hash(r) == hash(a), type(r).__name__, isinstance(r, weakref.ReferenceType)); del a; print(r(), hash(r) == hash(1))
b = A(2); s = weakref.ref(b, lambda x: print("never")); del s; del b
p = A(3); q = weakref.proxy(p, lambda x: print("proxy dead")); print(q.n, len(q), q + 1, q.m(), q == A(3), bool(q)); q.z = 5; print(p.z); del p; t(lambda: q.n)
for x in (1, "a", [], (), {}, None, 1.5): t(lambda: weakref.ref(x))
for x in (len, A, {1}, gc, (i for i in [])): print(weakref.ref(x)() is x)
f = lambda: 1; print(weakref.ref(f)() is f, weakref.proxy(f)())
w = A(4); m = weakref.WeakMethod(w.m); print(m()(), m == weakref.WeakMethod(w.m)); del w; print(m())
V = weakref.WeakValueDictionary(); k = A(5); V["k"] = k; V["t"] = A(6); print(list(V.items()), len(V), "k" in V, "t" in V, V.get("t", 0)); del k; print(dict(V)); t(lambda: V["k"])
K = weakref.WeakKeyDictionary(); k = A(7); K[k] = 1; print(list(K.items()), K[A(7)], k in K, K.keyrefs()[0]() is k); K.setdefault(k, 5); del k; print(len(K))
S = weakref.WeakSet(); x, y = A(8), A(9); S.add(x); S.add(y); print(len(S), x in S, sorted(e.n for e in S), S == {x, y}, S | {A(10)} >= S); S.discard(y); del x; print(len(S))
z = A(11); fin = weakref.finalize(z, print, "fin", 1, sep="-"); print(fin.alive, fin.peek()[1:] if 0 else fin.atexit); del z; print(fin.alive, fin())
z = A(12); fin = weakref.finalize(z, print, "called"); fin(); print(fin.alive); del z
z = A(13); fin = weakref.finalize(z, print, "at exit")
class Sl: __slots__ = ("a",)
class Sw: __slots__ = ("a", "__weakref__")
t(lambda: weakref.ref(Sl())); o = Sw(); print(weakref.ref(o)() is o)
class R(weakref.ref):
    def __new__(cls, o, cb=None, tag=None): self = super().__new__(cls, o, cb); self.tag = tag; return self
    def __init__(self, o, cb=None, tag=None): super().__init__(o, cb)
rr = R(o, None, "T"); print(rr.tag, rr() is o)
