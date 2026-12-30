# Long chains of `yield from` and `await`: what the program can see in the middle must not depend on how the values get out
import asyncio
import gc
import inspect
import sys
import threading
import traceback
import types


def show(f):
    try:
        print(f.__name__, f())
    except BaseException as e:
        print(f.__name__, type(e).__name__, e, "| context", type(e.__context__).__name__, "|", [(x.name, x.lineno) for x in traceback.extract_tb(e.__traceback__)][1:])


def deep(n, leaf):
    if n:
        r = yield from deep(n - 1, leaf)
        yield ("end", n, r)
        return n
    return (yield from leaf())


@show
def values():
    def leaf():
        a = yield 1
        b = yield a
        return (a, b)
    g = deep(5, leaf)
    return next(g), g.send("x"), g.send("y"), list(g)


@show
def frames():
    out = []
    def leaf():
        for i in range(3):
            f, names = sys._getframe(1), []
            while f and f.f_code.co_name in ("leaf", "deep"):
                names.append((f.f_code.co_name, f.f_lineno)); f = f.f_back
            out.append((names, len(traceback.extract_stack())))
            yield i
    list(deep(4, leaf))
    return len({x[1] for x in out}), out[0][0], out[2][0]


@show
def raising():
    def leaf():
        yield 1
        yield 2
        raise KeyError("in the leaf")
    g = deep(3, leaf)
    next(g); next(g)
    return next(g)


@show
def caught_halfway():
    def leaf():
        yield 1
        yield 2
        raise KeyError("k")
    def middle():
        try:
            yield from deep(2, leaf)
        except KeyError as e:
            yield "caught", len(traceback.extract_tb(e.__traceback__))
            yield sys.exc_info()[0]
        yield sys.exc_info()[0]
    return list(deep(2, middle))


@show
def handled_outside():
    def leaf():
        yield sys.exc_info()[0]
        yield sys.exc_info()[0]
        raise
    def middle():
        try: raise ValueError("outer")
        except ValueError: yield from deep(2, leaf)
    g = deep(2, middle)
    print(next(g), next(g))
    return next(g)


@show
def handled_by_the_caller():
    def leaf():
        for i in range(3): yield sys.exc_info()[0]
    g = deep(3, leaf)
    out = [next(g)]
    try: raise OSError
    except OSError: out.append(next(g))
    return out + [next(g)]


@show
def reentered():
    box = []
    def leaf():
        for i in range(3):
            for g in box:
                try: next(g)
                except ValueError as e: yield str(e)
            yield [g.gi_running for g in box], [g.gi_yieldfrom is None for g in box], [inspect.getgeneratorstate(g) for g in box]
    def wrap(n):
        g = deep(n, leaf) if n == 0 else pass_on(wrap(n - 1))
        box.append(g)
        return g
    def pass_on(it): yield from it
    g = wrap(3)
    return list(g), [inspect.getgeneratorstate(x) for x in box]


@show
def advanced_from_outside():
    def count():
        for i in range(12): yield i
        return "done"
    def pass_on(it): r = yield from it; yield "after", r
    c = count(); a = pass_on(c); b = pass_on(a); d = pass_on(b)
    out = [next(d), next(d), next(c), next(d), next(b), next(d), next(a), next(d)]
    return out, list(b), list(d), list(a)


@show
def shared_leaf():
    def count():
        for i in range(8): yield i
        return "r"
    def pass_on(it, name): r = yield from it; yield name, r
    c = count(); a = pass_on(pass_on(c, "a1"), "a2"); b = pass_on(pass_on(c, "b1"), "b2")
    out = []
    for i in range(12):
        for g in (a, b): out.append(next(g, "-"))
    return out


@show
def closed_in_the_middle():
    log = []
    def leaf():
        try:
            while True: yield len(log)
        except GeneratorExit: log.append("leaf closed"); raise
        finally: log.append("leaf over")
    def middle():
        try: yield from leaf()
        finally: log.append("middle over")
    m = middle(); g = deep(2, lambda: m)
    next(g); next(g); m.close()
    try: r = list(g)
    except BaseException as e: r = type(e).__name__
    h = deep(3, middle); next(h); next(h); h.close()
    k = deep(3, middle); next(k); next(k); del k; gc.collect()
    return r, log


@show
def thrown():
    def leaf():
        while True:
            try: x = yield "waiting"
            except LookupError as e: yield "leaf caught", repr(e)
            else: yield "got", x
    g = deep(4, leaf)
    out = [next(g), g.send(3), next(g), g.throw(KeyError(1)), next(g), g.send(4)]
    try: g.throw(TypeError("t"))
    except TypeError as e: out.append((str(e), len(traceback.extract_tb(e.__traceback__))))
    return out


@show
def stop_iteration_inside():
    def leaf():
        yield 1
        yield 2
        raise StopIteration(3)
    return list(deep(2, leaf))


@show
def recursion():
    def leaf():
        def down(n): return down(n + 1)
        yield 1
        yield 2
        try: down(0)
        except RecursionError: yield "too deep"
    return [x for x in deep(200, leaf)][:3]


@show
def other_iterators():
    class It:
        def __init__(self): self.n = 0
        def __iter__(self): return self
        def __next__(self):
            self.n += 1
            if self.n > 4: raise StopIteration("value")
            return self.n
    return list(deep(3, It)), list(deep(2, lambda: "abc")), list(deep(2, lambda: map(str, "ab")))


@show
def in_threads():
    def leaf():
        for i in range(3000): yield i
    total = []
    def work(): total.append(sum(x for x in deep(20, leaf) if type(x) is int))
    ts = [threading.Thread(target=work) for i in range(4)]
    for t in ts: t.start()
    for t in ts: t.join()
    return total


@show
def coroutines():
    @types.coroutine
    def step(x): return (yield x)
    async def level(n):
        if n: return await level(n - 1) + 1
        a = await step("a"); b = await step("b")
        try: await step("c")
        except KeyError: await step("caught")
        return a + b
    c = level(4)
    out = [c.send(None), c.send(10), c.send(20), c.throw(KeyError()), c.cr_running, c.cr_await.__name__]
    try: c.send(None)
    except StopIteration as e: out.append(e.value)
    return out


@show
def tasks():
    log = []
    async def level(n, who):
        if n: return await level(n - 1, who)
        for i in range(3): await asyncio.sleep(0); log.append((who, i))
        return who
    async def slow(n):
        if n: await slow(n - 1)
        else: await asyncio.sleep(30)
    async def main():
        r = await asyncio.gather(*[level(5, i) for i in range(3)])
        t = asyncio.create_task(slow(4)); await asyncio.sleep(0); await asyncio.sleep(0); t.cancel()
        try: await t
        except asyncio.CancelledError as e: r.append([x.name for x in traceback.extract_tb(e.__traceback__) if x.name in ("main", "slow", "sleep")])
        try: await asyncio.wait_for(slow(3), 0.01)
        except TimeoutError: r.append("timeout")
        return r
    return asyncio.run(main()), log


@show
def async_generators():
    async def leaf():
        for i in range(3): await asyncio.sleep(0); yield i
    async def pass_on(it):
        async for x in it: yield x
    async def main(): return [x async for x in pass_on(pass_on(leaf()))]
    return asyncio.run(main())
