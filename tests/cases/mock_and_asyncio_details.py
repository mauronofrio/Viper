import asyncio, gc, sys, io, traceback, typing, inspect
from unittest import mock
def t(n, f):
    try: print(n, f())
    except BaseException as e: print(n, type(e).__name__, str(e)[:150])
# asyncio
async def inner(): await asyncio.sleep(10)
async def stack():
    k = asyncio.create_task(inner(), name="k"); await asyncio.sleep(0)
    f = k.get_stack(); print(len(f), f[0].f_code.co_name, f[0].f_lineno > 0); b = io.StringIO(); k.print_stack(file=b); print("inner" in b.getvalue())
    print(repr(k).split("coro=")[1][:14], "running at" in repr(k)); k.cancel("why"); print(k.cancelling(), "cancelling" in repr(k))
    try: await k
    except asyncio.CancelledError as e: print("cancelled", e.args)
    print(k.get_stack(), k.cancelled())
asyncio.run(stack())
async def chain():
    async def run():
        try: raise ValueError("a")
        except ValueError: await fail()
    async def fail(): await asyncio.sleep(0); raise KeyError("b")
    try: await asyncio.create_task(run())
    except KeyError as e: print(repr(e.__context__))
    async def run2():
        try: raise ValueError(3)
        except ValueError as v:
            c = asyncio.current_task(); asyncio.get_running_loop().call_soon(c.cancel)
            try: await asyncio.sleep(5)
            except asyncio.CancelledError as e: print("ctx", repr(e.__context__))
    await asyncio.create_task(run2())
asyncio.run(chain())
async def lost():
    loop = asyncio.get_running_loop(); got = []; loop.set_exception_handler(lambda l, c: got.append((c["message"], sorted(c))))
    async def w(f): await f
    k = asyncio.ensure_future(w(loop.create_future())); await asyncio.sleep(0); k = None; gc.collect(); await asyncio.sleep(0); print(got)
    f = loop.create_future(); f.set_exception(ValueError("never")); del f; gc.collect(); print(got[-1])
asyncio.run(lost())
# mock
class A:
    async def am(self): return 1
    def m(self, x): return x
def fn(a, b=2): pass
t("aspec", lambda: type(mock.create_autospec(A)().m(1)).__name__); t("fspec", lambda: mock.create_autospec(fn)(1, 2, 3)); t("spec am", lambda: type(mock.Mock(spec=A).am).__name__)
t("iscoro", lambda: (asyncio.iscoroutinefunction(mock.Mock()), asyncio.iscoroutinefunction(mock.AsyncMock()), inspect.iscoroutinefunction(mock.AsyncMock())))
t("mopen", lambda: mock.mock_open(read_data="a\nb\n")().readlines())
def usem():
    with mock.patch("builtins.open", mock.mock_open(read_data="zz")) as m:
        with open("nofile") as f: r = f.read()
    return r, m.mock_calls
t("patch open", usem)
import _io; print(_io.StringIO is io.StringIO, _io.TextIOWrapper is io.TextIOWrapper, sorted(set(dir(_io)) & {"open", "FileIO", "BytesIO", "BufferedReader", "open_code", "text_encoding", "_IOBase"}))
# typing
class T1(typing.NamedTuple):
    a: int
    b: str = "x"
t("nt", lambda: (T1(1), T1._field_defaults, typing.get_type_hints(T1)))
U = typing.TypeVar("U")
class G[X, *Y, **Z]:
    a: "X"; b: "tuple[*Y]"
t("gth", lambda: typing.get_type_hints(G)); t("G", lambda: (G.__type_params__, G[int, str, [int]].__args__))
t("nodef", lambda: (typing.NoDefault, repr(typing.NoDefault), type(typing.NoDefault)()is typing.NoDefault))
def outer():
    class Eggs: pass
    class B[Eggs]:
        x: Eggs
        def f(self, a: Eggs) -> "Eggs": ...
    return B
t("nest", lambda: (typing.get_type_hints(outer()), typing.get_type_hints(outer().f)))
t("any", lambda: typing.Any()); t("isany", lambda: isinstance(1, typing.Any)); t("ref", lambda: repr(typing.List[list["C2"]]))
class ns: pass
setattr(ns, "a b", 1); t("setint", lambda: setattr(ns, 5, 1)); t("getint", lambda: getattr(ns, 5)); t("delint", lambda: delattr(ns(), 5)); t("hasint", lambda: hasattr(ns, 5))
import types
print({"co_name", "co_flags", "co_varnames"} <= set(dir(types.CodeType))); t("mc", lambda: mock.Mock(spec=types.CodeType).co_name is not None)
class K:
    x = 1
    async def go(self, a): return a
async def amock():
    m = mock.AsyncMock(return_value=3); print(await m(1), m.await_count); m.assert_awaited_once_with(1)
    a = mock.create_autospec(K, instance=True); a.go.return_value = 7; print(await a.go(5), a.go.await_args)
    try: a.go(1, 2, 3)
    except TypeError as e: print(e)
    with mock.patch.object(K, "go", autospec=True) as g: g.return_value = 9; print(await K().go(1), type(g).__name__)
    async with mock.MagicMock() as z: print(type(z).__name__)
    s = mock.AsyncMock(side_effect=[1, ValueError("x")]); print(await s())
    try: await s()
    except ValueError as e: print("ve", e)
    m = mock.MagicMock(); m.__aiter__.return_value = [1, 2]; print([x async for x in m])
asyncio.run(amock())
f = mock.create_autospec(fn, return_value=4); print(f(1), f.call_args, f.mock_calls); t("bad", lambda: f()); print(f.__name__, inspect.signature(f))
