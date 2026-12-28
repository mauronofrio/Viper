import asyncio
import contextlib
import io
import sys
from contextlib import AsyncExitStack, ExitStack, aclosing, asynccontextmanager, closing, contextmanager, nullcontext, suppress


@contextmanager
def cm(n):
    "about cm"
    print("in", n)
    try:
        yield n
    except KeyError as e:
        print("swallowed", e)
    finally:
        print("out", n)


with cm(1) as x: print(x)
with cm(2): raise KeyError("k")


@cm(3)
def decorated(a): return a + 1


print(decorated(1), decorated(2), cm.__name__, cm.__doc__)
try:
    with cm(4): raise ValueError("v")
except ValueError as e:
    print("through", e)


@contextmanager
def never():
    if False: yield


@contextmanager
def twice():
    yield
    yield


for c in (never, twice):
    try:
        with c(): pass
    except RuntimeError as e:
        print(e)


@asynccontextmanager
async def acm(n):
    print("ain", n)
    try:
        yield n
    finally:
        print("aout", n)


class A:
    async def aclose(self): print("aclosed")


@acm("deco")
async def adeco(): return "r"


async def main():
    async with acm(1) as x: print(x)
    print(await adeco())
    async with aclosing(A()): print("body")
    async with nullcontext(5) as five: print(five)
    async with AsyncExitStack() as s:
        await s.enter_async_context(acm(2))
        s.enter_context(cm(5))
        s.callback(print, "callback", end="!\n")

        async def bye(*a): print("bye", *a)
        s.push_async_callback(bye, 1)
        s.push_async_exit(bye)
    try:
        async with acm(3): raise ValueError("z")
    except ValueError as e:
        print("async through", e)


asyncio.run(main())
with ExitStack() as s:
    s.enter_context(cm(6))
    s.push(lambda t, v, tb: print("exit", t, v) or True)
    raise OSError("gone")
try:
    with ExitStack() as s:
        s.callback(lambda: 1 / 0)
        raise KeyError("first")
except ZeroDivisionError as e:
    print(repr(e), repr(e.__context__))
with suppress(OSError, KeyError): raise KeyError
with closing(io.StringIO("a")) as f: pass
print(f.closed)
with contextlib.redirect_stdout(io.StringIO()) as out: print("hidden")
print(repr(out.getvalue()))
with contextlib.redirect_stderr(io.StringIO()) as err: print("e", file=sys.stderr)
print(repr(err.getvalue()), issubclass(cm(1).__class__, contextlib.AbstractContextManager))


class Own:
    def __enter__(self): return self
    def __exit__(self, *a): pass


print(isinstance(Own(), contextlib.AbstractContextManager), isinstance(5, contextlib.AbstractContextManager))
