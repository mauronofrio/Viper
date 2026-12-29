# Names of generators, contexts through `yield from`, coroutines awaited twice, generators in cycles, frames of what is over.
import asyncio, gc, inspect, sys, types, warnings, weakref


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:120])
    except BaseException as e: print(type(e).__name__, e, "|", repr(e.__context__), repr(e.__cause__))


def func(): yield 1
g = func(); g.__name__ = "a"; g.__qualname__ = "b"; print(g.__name__, g.__qualname__, repr(g)[:20])
for n in ("__name__", "__qualname__"): t(setattr, g, n, 1); t(delattr, g, n)
func.__qualname__ = "q.new"; func.__name__ = "new"; g = func(); print(g.__name__, g.__qualname__, repr(g)[:24]); print(g.gi_code is func.__code__, g.gi_code.co_name)
async def co(): return 1
co.__name__ = "cn"; co.__qualname__ = "cq"; c = co(); print(c.__name__, c.__qualname__, repr(c)[:24], c.cr_code is co.__code__); c.close()
async def ag(): yield 1
ag.__name__ = "an"; c = ag(); print(c.__name__, c.ag_code is ag.__code__)
def f(): yield
def g():
    try: raise KeyError("a")
    except Exception: yield from f()
x = g(); x.send(None); t(x.throw, ValueError)
def g():
    try: raise KeyError("a")
    except Exception: yield
x = g(); x.send(None); t(x.throw, ValueError("v"))
def h():
    try: yield from g()
    except ValueError as e: print(repr(e), repr(e.__context__)); raise TypeError("t")
x = h(); next(x); t(x.throw, ValueError("w"))
def outer():
    x = g(); next(x)
    try: raise OSError("o")
    except OSError: x.throw(ValueError("z"))
t(outer)
@types.coroutine
def nop(): yield
async def coroutine(): await nop()
async def waiter(c): await c
c = coroutine(); c.send(None); t(waiter(c).send, None); t(c.send, None); t(waiter(c).send, None); t(c.send, None)
class Fin:
    pass
seen = []
def gen():
    keep = Fin(); r = weakref.ref(keep, lambda _: seen.append("gone"))
    try:
        me = yield
        yield 1
    finally: seen.append("finally")
g = gen(); next(g); g.send(g); del g; gc.collect(); print(seen); seen.clear()
def gen2(box):
    try: yield 1
    finally: seen.append("two")
b = []; g = gen2(b); b.append(g); next(g); r = weakref.ref(g); del b, g; gc.collect(); print(seen, r() is None); seen.clear()
async def cyc(box):
    try: await nop()
    finally: seen.append("three")
b = []; c = cyc(b); b.append(c); c.send(None); r = weakref.ref(c); del b, c; gc.collect(); print(seen, r() is None); seen.clear()
b = []; g = (x for x in b); b.append(g); r = weakref.ref(g); del b, g; gc.collect(); print(r() is None)
class Obj:
    def run(self):
        while True: yield self
o = Obj(); o.g = o.run(); next(o.g); r = weakref.ref(o); del o; gc.collect(); print(r() is None)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    class K:
        async def m(self): pass
    K().m(); gc.collect()
    def local():
        async def inner(): pass
        inner()
    local(); gc.collect(); print([str(x.message) for x in w])
async def plain(): pass
c = plain(); fr = c.cr_frame; print(fr is not None, inspect.getcoroutinestate(c)); c.close(); print(c.cr_frame, inspect.getcoroutinestate(c)); fr.clear()
g = func(); fr = g.gi_frame; next(g); t(fr.clear); print(list(g), g.gi_frame); fr.clear(); g = func(); g.gi_frame.clear(); print(list(g))
def running():
    try: sys._getframe().clear()
    except RuntimeError as e: yield str(e)
print(list(running()))
c = plain(); print("__iter__" in dir(c.__await__()), "__await__" in dir(c), repr(c.__await__())[:26]); c.close()
print([bool(plain.__code__.co_flags & k) for k in (inspect.CO_COROUTINE, inspect.CO_GENERATOR, inspect.CO_ASYNC_GENERATOR)], [bool(func.__code__.co_flags & k) for k in (inspect.CO_COROUTINE, inspect.CO_GENERATOR, inspect.CO_ASYNC_GENERATOR)], [bool(ag.__code__.co_flags & k) for k in (inspect.CO_COROUTINE, inspect.CO_GENERATOR, inspect.CO_ASYNC_GENERATOR)])
print(sys.get_coroutine_origin_tracking_depth()); c = plain(); print(c.cr_origin); c.close(); t(sys.set_coroutine_origin_tracking_depth, -1)
sys.set_coroutine_origin_tracking_depth(1); c = plain(); print(len(c.cr_origin), c.cr_origin[0][2], len(c.cr_origin[0])); c.close(); sys.set_coroutine_origin_tracking_depth(0)
class Broken:
    def __iter__(self): return self
    def __next__(self): return 1
    def __getattr__(self, a): 1 / 0
def over(): yield from Broken()
seen = []; old, sys.unraisablehook = sys.unraisablehook, lambda u: seen.append(u.exc_type.__name__)
g = over(); next(g); t(g.send, 1); g = over(); next(g); t(g.throw, AttributeError); g = over(); next(g); g.close(); sys.unraisablehook = old; print(set(seen))
class N:
    def __init__(s): s.kids = [K(s) for _ in range(3)]; s.it = s.walk(); next(s.it)
    def walk(s):
        for k in s.kids: yield k
class K:
    def __init__(s, p): s.p = p
class C:
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def run(s):
        with s as me:
            x = [y for y in (me,)]
            yield x
    def loop(s):
        while True: z = yield from s.run()
class D:
    async def wait(s): await s.fut
    async def main(s): await s.wait()
o = N(); r = weakref.ref(o); del o; gc.collect(); print(r() is None)
o = C(); o.g = o.loop(); next(o.g); r = weakref.ref(o); del o; gc.collect(); print(r() is None)
async def main():
    d = D(); d.fut = asyncio.get_running_loop().create_future(); d.t = asyncio.create_task(d.main()); await asyncio.sleep(0)
    r = weakref.ref(d); d.t._log_destroy_pending = False; del d; gc.collect(); print(r() is None)
asyncio.run(main())
