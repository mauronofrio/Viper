# asend(), athrow() and aclose(), driven by hand: what each step gives in every state.
import asyncio, gc, types, warnings


def t(n, f, *a):
    try: print(n, repr(f(*a))[:60])
    except BaseException as e: print(n, type(e).__name__, e)


@types.coroutine
def pause(v): return (yield v)
class Mine(Exception): pass


async def stubborn():
    try: await pause("a")
    except GeneratorExit: await pause("b")
    return
    yield
s = stubborn().asend(None); t(1, s.send, None); t(2, s.close); t(3, s.send, None); t(4, s.close)
async def late():
    try: yield 1
    except Mine:
        try: await pause("c")
        except GeneratorExit: await pause("d")
g = late(); t(5, g.asend(None).send, None); s = g.athrow(Mine); t(6, s.send, None); t(7, s.close)
async def two():
    try: yield 1
    except Mine: await pause("m"); yield 2
    yield 3
for kind in ("asend", "athrow", "aclose"):
    g = two(); t(kind, g.asend(None).send, None); a = g.asend(None) if kind == "asend" else g.athrow(Mine) if kind == "athrow" else g.aclose()
    t(8, a.send, None); t(9, a.throw, Mine); t(10, a.send, None); t(11, a.throw, KeyError); t(12, a.close); t(13, g.asend(None).send, None); t(14, g.athrow(Mine).send, None); t(15, g.aclose().send, None)
g = two(); a, b = g.athrow(Mine), g.asend(None); t(16, a.send, 5); t(17, b.send, 5); a.close(); b.close()
async def slow():
    try: await pause(1)
    finally: await pause(2)
    yield 1
g = slow(); a, b, c, d = g.asend(None), g.asend(None), g.athrow(Mine), g.aclose(); t(18, a.send, None); t(19, b.send, None); t(20, b.send, None); t(21, c.throw, Mine); t(22, d.send, None); t(23, d.send, None); t(24, a.throw, Mine); t(25, a.send, None); t(26, g.aclose().send, None)
async def bare():
    x = yield
    print("got", x)
    yield
async def main():
    async for x in bare(): print("item", x)
    g = bare(); await g.asend(None); print(await g.asend(4)); await g.aclose(); await g.aclose(); t(27, g.aclose().send, None)
    try: await g.asend(None)
    except StopAsyncIteration: print("over")
    try: await g.athrow(Mine)
    except Mine: print("mine")
    except StopAsyncIteration: print("over")
    g = bare()
    try: await g.athrow(Mine)
    except Mine: print("mine at the start")
    try: await g.asend(None)
    except StopAsyncIteration: print("over")
    print(await anext(bare(), 5), await anext(g, 5))
asyncio.run(main())
def gen():
    raise StopIteration("s")
    yield
try: next(gen())
except RuntimeError as e: print(e, repr(e.__cause__), e.__context__ is e.__cause__, e.__suppress_context__)
async def ag():
    raise StopAsyncIteration("s")
    yield
try: ag().asend(None).send(None)
except RuntimeError as e: print(e, repr(e.__cause__), e.__context__ is e.__cause__, e.__suppress_context__)
g = (x for x in ()); print(g.__name__, g.__qualname__)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    for f in (lambda g: g.asend(None), lambda g: g.athrow(Mine), lambda g: g.aclose(), lambda g: g.__anext__()): f(bare()); gc.collect()
    print([str(x.message) for x in w])
