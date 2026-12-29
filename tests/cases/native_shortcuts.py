# What the runtime does in C++ in place of Python code: locks, itertools.chain, context variables, absent attributes, arguments.
import contextvars, copy, itertools, re, threading
def show(f, *a, **k):
    try: print(repr(f(*a, **k))[:150])
    except BaseException as e: print(type(e).__name__, re.sub("0x[0-9A-Fa-f]+", "0x", str(e))[:150])
class Named(type(threading.RLock())):
    def __init__(self, name): self.name = name; super().__init__()
n = Named("x")
with n:
    with n: print(n.name, n._is_owned(), n._recursion_count())
print(n._is_owned(), n.acquire(False), n.release()); show(n.release)
l = threading.Lock(); print(l.acquire(), l.locked(), l.acquire(False), l.acquire(timeout=.01), l.acquire(blocking=False)); l.release(); show(l.release); show(l.acquire, False, 1); show(l.acquire, timeout=-2)
with l: print(l.locked())
r = threading.RLock(); out = []
def other(): out.append(r.acquire(blocking=False)); show(r.release)
with r: t = threading.Thread(target=other); t.start(); t.join()
print(out); total = 0
def add():
    global total
    for _ in range(3000):
        with r:
            with r: x = total; total = x + 1
ts = [threading.Thread(target=add) for _ in range(6)]; [t.start() for t in ts]; [t.join() for t in ts]; print(total)
c = threading.Condition(r); got = []
def wait():
    with c:
        with c:
            while not got: c.wait()
            got.append(r._recursion_count())
t = threading.Thread(target=wait); t.start()
with c: got.append("go"); c.notify_all()
t.join(); print(got, r._is_owned())
# chain
ch = itertools.chain([1, 2], (), "ab", {3: 4}); print(next(ch), list(ch), list(ch), type(ch), iter(ch) is ch, list(itertools.chain()), list(itertools.chain.from_iterable([[1], "x"])), isinstance(ch, itertools.chain))
show(lambda: list(itertools.chain([1], 5))); show(lambda: list(itertools.chain.from_iterable(3))); show(lambda: itertools.chain(a=1))
k = itertools.chain([1], 5, [2]); print(next(k)); show(next, k); show(next, k); show(lambda: next(k, "end"))
def g():
    yield [1]
    yield (x for x in "yz")
    raise KeyError("inside")
k = itertools.chain.from_iterable(g()); print(next(k), next(k), next(k)); show(next, k); show(lambda: next(k, "end"))
class Sub(itertools.chain):
    def twice(self): return [x * 2 for x in self]
print(Sub([1], [2]).twice(), type(Sub.from_iterable([[1]])).__name__, repr(ch)[:23])
z = itertools.chain([1]); z2 = itertools.chain(z, z); print(list(z2))
# context variables
v = contextvars.ContextVar("v", default=1); w = contextvars.ContextVar("w"); print(v.get(), v.get(5), w.get(7)); show(w.get);
t = v.set(2); print(v.get(), t.old_value is contextvars.Token.MISSING, t.var is v); v.reset(t); print(v.get()); show(v.reset, t)
x = contextvars.copy_context(); print(x.run(lambda: (v.set(9), v.get())[1]), v.get(), x[v], list(x) == [v], w in x); show(lambda: x.run(lambda: x.run(print)))
show(lambda: x.run(lambda: 1 / 0)); print(v.get()); v.set(3); seen = []; t = threading.Thread(target=lambda: seen.append((v.get(), w.get(None)))); t.start(); t.join(); print(seen, v.get())
# attributes that are not there, then are
class A: pass
class B(A): pass
b = B(); print([hasattr(b, "zed") for _ in range(3)], getattr(b, "zed", 0)); A.zed = 5; print(b.zed); del A.zed; print(hasattr(b, "zed")); b.zed = 6; print(b.zed, getattr(b, "zed", 0)); del b.zed; print(getattr(b, "zed", 0))
A.__getattr__ = lambda self, n: "made " + n; print(b.zed, b.zed); del A.__getattr__; print(hasattr(b, "zed")); b.__dict__["zed"] = 7; print(b.zed); del b.__dict__["zed"]; print(hasattr(b, "zed")); b.__class__ = type("C", (), {"zed": 8}); print(b.zed)
class P:
    n = 0
    @property
    def p(self): self.n += 1; return self.n
    @staticmethod
    def s(): return "s"
    @classmethod
    def c(cls): return cls.__name__
    def m(self): return self.n
for i in range(3): p = P(); print(p.p, p.s(), p.c(), p.m(), p.n, p.__class__.__name__, p.__dict__, p.__doc__, end="; ")
print(); many = P(); [setattr(many, "a%d" % i, i) for i in range(100)]; print(sum(getattr(many, "a%d" % i) for i in range(100)), hasattr(many, "a100"), len(many.__dict__)); m2 = copy.copy(many); print(m2.a99, len(vars(m2)))
# hashing
class H:
    def __init__(s, v): s.v = v
    def __eq__(s, o): return s.v == o.v
    def __hash__(s): return s.v
class N:
    def __eq__(s, o): return True
class M(H): __hash__ = None
print(len({H(1), H(1), H(-1), H(-2)}), hash(H(-1)), hash(H(True))); show(hash, N()); show(hash, M(1)); show(hash, H("x")); H.__hash__ = lambda s: 4; print(hash(H(1))); H.__hash__ = None; show(hash, H(1)); q = A(); print(hash(q) == hash(q))
# many arguments
def f(a, b=2, *c, d, e=5, **k): return a, b, c, d, e, k
def big(a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10=10, a11=11, a12=12, *, z=1): return a0 + a12 + z
show(f, 1, d=4); show(f, 1, 2, 3, d=4, x=6); show(f, 1); show(f, d=1); show(f, 1, a=2, d=3); show(big, *range(10)); show(big, *range(13), z=5); show(big, *range(14)); show(big, 1)
class Meta(type):
    def __call__(cls, *a, **k): return ("meta", cls.__name__, a, k, super().__call__())
class Q(metaclass=Meta): pass
class New:
    def __new__(cls, *a, **k): o = super().__new__(cls); o.a = a, k; return o
print(Q(1, b=2)[:4], New(1, 2, c=3).a, New().a)
print("abc".encode("ascii"), "é".encode("latin-1"), b"abc".decode("ASCII"), "x".encode("UTF_8"), b"\xc3\xa9".decode()); show("é".encode, "ascii"); show("a".encode, "nope"); show(b"\xff".decode)
# young and old objects in cycles
import gc, weakref
class Node: pass
old = [Node() for _ in range(30000)]; gc.collect(); refs = []
for i in range(60000):
    a, b = Node(), Node(); a.b, b.a = b, a
    if i % 10000 == 0: refs.append(weakref.ref(a))
    if i % 5000 == 0: old[i // 5000].young = a
del a, b; gc.collect(); print([r() is not None for r in refs], sum(hasattr(o, "young") and o.young.b.a is o.young for o in old)); old.clear(); gc.collect(); print([r() for r in refs])
