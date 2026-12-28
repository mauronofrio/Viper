# reference cycles are freed: by gc.collect() and, without it, as garbage piles up
import collections, functools, gc, itertools, sys, threading, weakref
gc.collect()


class N:
    def __init__(self, name="n"): self.name = name
    def m(self): return self.name


def dead(make):
    """Whether what `make` returns (something in a cycle) goes away with gc.collect() and not before."""
    r = weakref.ref(make()); before = r() is not None; gc.collect(); return before, r() is None


def ring(link):
    def make():
        a, b = N("a"), N("b"); link(a, b); link(b, a); return a
    return make


def attr(a, b): a.x = b
print("attribute", dead(ring(attr)))
print("list", dead(ring(lambda a, b: setattr(a, "l", [1, [b]]))))
print("dict", dead(ring(lambda a, b: setattr(a, "d", {1: {b: 2}}))))
print("tuple set", dead(ring(lambda a, b: setattr(a, "t", (1, {(b, 2)}, frozenset([b]))))))
print("deque", dead(ring(lambda a, b: setattr(a, "q", collections.deque([b])))))
print("__dict__", dead(ring(lambda a, b: a.__dict__.update(o=b))))
print("bound", dead(ring(lambda a, b: setattr(a, "f", b.m))))
print("closure", dead(ring(lambda a, b: setattr(a, "f", lambda: b))))
print("default", dead(ring(lambda a, b: setattr(a, "f", lambda z=b, *, y=a: z))))
print("partial", dead(ring(lambda a, b: setattr(a, "f", functools.partial(b.m)))))
print("iterator", dead(ring(lambda a, b: setattr(a, "i", iter([b])))))
print("defaultdict", dead(ring(lambda a, b: setattr(a, "d", collections.defaultdict(lambda: b)))))


class Slots:
    __slots__ = ("x", "__weakref__")
def slots():
    a = Slots(); a.x = a; return a
print("slots", dead(slots))


class L(list): pass
class D(dict): pass
def sub(c):
    def make():
        a = c(); a.me = a
        if c is L: a.append(a)
        else: a[1] = a
        return a
    return make
print("subclasses", dead(sub(L)), dead(sub(D)))


class E(ValueError): pass
def error():
    try: raise E("x")
    except E as e: e.args = (e,); e.me = [e]; return e
print("exception", dead(error))


def local_class():
    class C:
        def me(self): return __class__
        @property
        def p(self): return C
        @classmethod
        def k(cls): return C
    C.o = C(); return C
print("class", dead(local_class))


def recursive():
    def f(n): return n and f(n - 1)
    f(3); return f
print("recursive function", dead(recursive))

# how many: as in CPython
def count(f): gc.collect(); f(); return gc.collect()
def one(): a = []; a.append(a)
def three(): a = {}; b = [a]; a[1] = (b, 5)
print("collected", count(one), count(three), count(lambda: None), gc.garbage)

# finalizers and callbacks
log = []
class F(N):
    def __del__(self): log.append((self.name, hasattr(self, "other") and self.other.name))
def pair(): a, b = F("1"), F("2"); a.other, b.other = b, a
pair(); print(log); gc.collect(); print(sorted(log)); log.clear()

kept = []
class Lazarus(N):
    def __del__(self): log.append("del"); kept.append(self)
def rise(): z = Lazarus("z"); z.me = z; z.data = [1, 2]
rise(); gc.collect(); print(log, kept[0].name, kept[0].data, kept[0].me is kept[0]); r = weakref.ref(kept[0]); kept.clear(); gc.collect(); print(log, r() is None); log.clear()
z = Lazarus("y"); del z; print(log, len(kept)); kept.clear(); print(log, len(kept)); log.clear()

def watched(): a = N(); a.me = a; return weakref.ref(a, lambda r: log.append(r() is None))
w = watched(); gc.collect(); print(log); log.clear()
def inner(): a = N(); a.me = a; a.w = weakref.ref(a, lambda r: log.append("never"))
inner(); gc.collect(); print(log)
def fin(): a = N(); a.me = a; weakref.finalize(a, log.append, "finalize")
fin(); gc.collect(); print(log); log.clear()
class Bad:
    def __init__(self): self.me = self
    def __del__(self): self.gone = self.me; del self.me; log.append(1)
Bad(); gc.collect(); print(log); log.clear()

# what is still used stays
keep = N("root"); keep.child = N("child"); keep.child.parent = keep; keep.f = lambda: keep.child; g = (x for x in [keep.child]); k = keep.child.m; gc.collect()
print(keep.f().parent.name, next(g).name, k()); keep = None; gc.collect(); print(k(), k.__self__.parent.name)
def gen():
    a = N("in generator"); a.me = a; a.l = [a]
    yield 1
    yield a.me.l[0].name
g = gen(); next(g); gc.collect(); print(next(g))
def frame():
    a = N("in frame"); a.me = a; x = [a]; del a; gc.collect(); return x[0].me.name
print(frame(), sorted([3, 1, 2], key=lambda v: (gc.collect(), v)[1]), [gc.collect() * 0 + i for i in range(3)], max([N("q")], key=lambda v: gc.collect()).name)

# without asking
alive = 0
class Count:
    def __init__(self): global alive; alive += 1; self.me = self; self.data = [self, {1: self}]
    def __del__(self): global alive; alive -= 1
top = 0
for i in range(200000):
    Count(); top = max(top, alive)
print("automatic", top < 60000); gc.collect(); print(alive)
def deep():
    a = first = N()
    for _ in range(100000): b = N(); a.x = b; b.y = a; a = b
    first.last = a
deep(); print("long chain", gc.collect() > 100000)
gc.disable(); print(gc.isenabled()); alive = 0
for i in range(60000): Count()
print("disabled", alive); gc.enable(); gc.collect(); print(alive)

def work():
    for i in range(30000): a = Count(); a.l = [a, i]
ts = [threading.Thread(target=work) for _ in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]; del ts; gc.collect(); print("threads", alive)
a = [1, "x"]; b = {"k": a}; print(gc.get_referents(b) == ["k", a] or gc.get_referents(b) == [a], any(x is b for x in gc.get_referrers(a)), any(x is b for x in gc.get_objects()))
