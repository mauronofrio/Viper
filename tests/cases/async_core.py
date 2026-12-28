import types, inspect, sys
from collections.abc import Coroutine, Awaitable, AsyncIterator, AsyncGenerator, AsyncIterable
def run(c, sends=None):
    out = []; v = None
    try:
        while True: r = c.send(v); out.append(r); v = sends.pop(0) if sends else None
    except StopIteration as e: return e.value, out
@types.coroutine
def tick(x): return (yield x)
class Aw:
    def __init__(self, v): self.v = v
    def __await__(self): r = yield self.v; return (self.v, r)
async def f(a, b=2, *c, k=3): return a + b + k + await tick("t") 
async def g():
    x = await f(1, k=10); y = await Aw("aw"); return x, y
print(run(g(), [5, 6])); c = f(1); print(type(c).__name__, inspect.iscoroutine(c), inspect.isawaitable(c), inspect.iscoroutinefunction(f), inspect.iscoroutinefunction(run), isinstance(c, (Coroutine)), isinstance(c, Awaitable), isinstance(c, types.CoroutineType), c.__name__); c.close()
try: c.send(None)
except RuntimeError as e: print(e)
for bad in (lambda: iter(c), lambda: next(c), lambda: [*c]):
    try: bad()
    except TypeError as e: print(e)
async def bada(): await 5
try: run(bada())
except TypeError as e: print(e)
async def badb(): await [1]
try: run(badb())
except TypeError as e: print(e)
async def stop(): raise StopIteration(1)
try: run(stop())
except RuntimeError as e: print(e)
class CM:
    def __init__(self, n, eat=False): self.n, self.eat = n, eat
    async def __aenter__(self): print("enter", self.n, await tick("e")); return self.n
    async def __aexit__(self, t, v, tb): print("exit", self.n, t and t.__name__, v, await tick("x")); return self.eat
async def w():
    async with CM(1) as a, CM(2) as b: print(a, b)
    async with CM(3, True): raise ValueError("eaten")
    try:
        async with CM(4): raise KeyError("out")
    except KeyError as e: await tick(0); print("caught", e)
    for i in range(3):
        async with CM(i):
            if i == 0: continue
            break
    async with CM(9): return "ret"
print(run(w()))
class AI:
    def __init__(self, n): self.i, self.n = 0, n
    def __aiter__(self): return self
    async def __anext__(self):
        await tick("n"); self.i += 1
        if self.i > self.n: raise StopAsyncIteration
        return self.i
async def loops():
    async for i in AI(3): print(i, end=" ")
    else: print("else")
    async for i in AI(5):
        if i == 2: continue
        if i == 4: break
        print("i", i)
    print([i async for i in AI(3)], {i: await tick(i) async for i in AI(4) if i % 2}, {i async for i in AI(2)}, [await tick(x) for x in "ab"], [(i, j) async for i in AI(2) for j in range(2)])
    g = (i * 2 async for i in AI(3)); print(type(g).__name__, [x async for x in g]); h = (await tick(x) for x in "ab"); print(type(h).__name__, [x async for x in h])
    print(await anext(AI(1)), await anext(AI(0), "dflt"), type(aiter(AI(1))).__name__)
    try: await anext(AI(0))
    except StopAsyncIteration: print("SAI")
print(run(loops(), list(range(3)))[0])
async def ag(n):
    try:
        for i in range(n):
            r = yield i; await tick("ag")
            if r: print("sent", r)
    except ValueError as e: print("ag caught", e); yield "v"
    finally: await tick("fin"); print("ag fin")
async def useag():
    a = ag(3); print(type(a).__name__, inspect.isasyncgen(a), inspect.isasyncgenfunction(ag), isinstance(a, AsyncGenerator), isinstance(a, AsyncIterator), hasattr(a, "__aiter__"))
    print([x async for x in a]); a = ag(5); print(await a.__anext__(), await a.asend("S"), await a.athrow(ValueError("z")))
    try: await a.__anext__()
    except StopAsyncIteration: print("end")
    a = ag(5); await anext(a); await a.aclose(); print(await anext(a, None))
    n = a.__anext__()
    try: await n
    except StopAsyncIteration: pass
    try: await n
    except RuntimeError as e: print(e)
    async def bad(): yield 1; raise StopAsyncIteration
    try: [x async for x in bad()]
    except RuntimeError as e: print(e)
print(run(useag())[0])
class K:
    async def m(self): return await self.n() + 1
    async def n(self): return 41
    @staticmethod
    async def s(): return "s"
    @classmethod
    async def c(cls): return cls.__name__
    async def __call__(self): return "call"
    def lam(self): return (lambda: self.m())()
    async def sup(self): return "K"
class L(K):
    async def sup(self): return "L" + await super().sup()
k = L(); print(run(k.m()), run(k.s()), run(k.c()), run(k()), run(k.lam()), run(k.sup()))
async def cancel():
    try: await tick("wait")
    except GeneratorExit: print("closing"); raise
    finally: print("cleanup")
c = cancel(); c.send(None); c.close()
async def deep(n): return n if n == 0 else 1 + await deep(n - 1)
print(run(deep(300)))
async def notiter():
    async for x in [1]: pass
try: run(notiter())
except TypeError as e: print(e)
async def notcm():
    async with 5: pass
try: run(notcm())
except TypeError as e: print(str(e)[:70])
async def thr():
    try: await tick(1)
    except ZeroDivisionError as e: return "thrown " + str(e)
c = thr(); c.send(None)
try: c.throw(ZeroDivisionError("zz"))
except StopIteration as e: print(e.value)
