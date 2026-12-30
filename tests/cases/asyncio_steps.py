# How tasks, futures and handles of asyncio move on: every way a step may end
import asyncio
import contextvars
import re
import traceback

var = contextvars.ContextVar("var", default="none")


def clean(x): return re.sub(r"0x[0-9a-fA-F]+", "0x", re.sub(r"\S*asyncio_steps\.py:\d+", "FILE", str(x)))
async def show(name, aw):
    try: r = await aw
    except BaseException as e: r = type(e).__name__, clean(e)
    print(name, r)
def names(e): return [f.name for f in traceback.extract_tb(e.__traceback__) if "asyncio_steps" in f.filename]


class Yields:
    def __init__(self, v): self.v = v
    def __await__(self): return (yield self.v)
class Own(asyncio.Future):
    def add_done_callback(self, f, *, context=None): print("own add_done_callback"); super().add_done_callback(f, context=context)
    def result(self): print("own result"); return super().result()
class Foreign:
    _asyncio_future_blocking = True
    def __init__(self, loop): self.loop, self.calls = loop, []
    def get_loop(self): return self.loop
    def add_done_callback(self, f, *, context=None): self.loop.call_soon(f, self, context=context)
    def result(self): return "foreign"
    def cancel(self, msg=None): return False
    def __await__(self): yield self; return self.result()


async def results():
    loop = asyncio.get_running_loop()
    async def give(v): await asyncio.sleep(0); return v
    async def fail(e): await asyncio.sleep(0); raise e
    async def deep(e): await fail(e)
    await show("value", asyncio.create_task(give(5))); await show("none", asyncio.create_task(give(None)))
    for e in (ValueError("v"), StopIteration(3), StopAsyncIteration(4), asyncio.CancelledError("c"), KeyError("k")): await show("error", asyncio.create_task(deep(e)))
    t = asyncio.create_task(deep(ZeroDivisionError("z")))
    try: await t
    except ZeroDivisionError as e: print(names(e), e.__context__, t.exception() is e, t.done(), t.cancelled())
    try: t.result()
    except ZeroDivisionError as e: print(names(e))
    for v in (5, "x", None): await show("yields", asyncio.create_task(give2(Yields(v))))
    await show("foreign", asyncio.create_task(give2(Foreign(loop))))
    f = Own(); t = asyncio.create_task(give2(f)); await asyncio.sleep(0); f.set_result("own"); await show("own", t)
    other = asyncio.new_event_loop(); f = other.create_future(); t = asyncio.create_task(give2(f))
    try: await t
    except RuntimeError as e: print(clean(e)[:12], "attached to a different loop" in str(e))
    other.close()
    async def me(): await asyncio.current_task()
    t = asyncio.create_task(me())
    try: await t
    except RuntimeError as e: print(clean(e)[:32])
async def give2(a): return await a


async def futures():
    loop = asyncio.get_running_loop(); seen = []; f = loop.create_future()
    f.add_done_callback(lambda x: seen.append(("a", x is f, var.get()))); var.set("later"); cb = lambda x: seen.append(("b", var.get())); f.add_done_callback(cb); f.add_done_callback(cb); print(f.remove_done_callback(cb), f.remove_done_callback(cb)); f.add_done_callback(cb, context=contextvars.Context())
    for g in (f.result, f.exception): 
        try: g()
        except asyncio.InvalidStateError as e: print(e)
    f.set_result(1); print(f.done(), f.result(), f.exception(), seen); await asyncio.sleep(0); print(seen); f.add_done_callback(lambda x: seen.append("c")); await asyncio.sleep(0); print(seen[-1])
    for g in (lambda: f.set_result(2), lambda: f.set_exception(ValueError())):
        try: g()
        except asyncio.InvalidStateError as e: print(clean(e))
    print(f.cancel(), f.cancelled(), clean(repr(f))); f = loop.create_future(); print(clean(repr(f)), f.cancel("m"), f.cancelled(), f.done()); await show("cancelled", f)
    f = loop.create_future(); f.set_exception(ValueError); await show("exception", f); f = loop.create_future()
    try: f.set_exception(StopIteration())
    except TypeError as e: print("stop", e)
    if f.done(): await show("stop", f)
    f = loop.create_future(); f.set_exception(KeyError("t")); 
    for _ in range(2):
        try: f.result()
        except KeyError as e: print(names(e))
    f = loop.create_future(); i = f.__await__(); print(i.send(None) is f, f._asyncio_future_blocking, iter(i) is i); f.set_result("sent")
    try: i.send(None)
    except StopIteration as e: print("stop", e.value)
    f = loop.create_future(); i = f.__await__(); next(i)
    try: i.throw(KeyError("thrown"))
    except KeyError as e: print(e)
    i.close(); f.set_result(5)
    try: next(f.__await__())
    except StopIteration as e: print("stop", e.value)
    t = asyncio.create_task(asyncio.sleep(0, "slept"), name="mine"); print(t.get_name(), t.get_coro().__name__, t._must_cancel, clean(repr(t))[:40])
    for g in (lambda: t.set_result(1), lambda: t.set_exception(ValueError())):
        try: g()
        except RuntimeError as e: print(e)
    print(await t); t.set_name(5); print(t.get_name())
    for a, k in (((), {}), ((5,), {}), ((asyncio.sleep,), {})):
        try: asyncio.Task(*a, **k)
        except TypeError as e: print(clean(e)[:40])


async def cancelling():
    log = []
    async def stubborn():
        try: await asyncio.sleep(100)
        except asyncio.CancelledError as e: log.append(e.args); asyncio.current_task().uncancel(); return "survived"
    async def plain():
        try: await asyncio.sleep(100)
        finally: log.append("finally")
    async def never(): log.append("never")
    t = asyncio.create_task(stubborn()); await asyncio.sleep(0); print(t.cancel("why"), t.cancelling()); await show("stubborn", t); print(t.cancelling(), t.cancel())
    t = asyncio.create_task(plain()); await asyncio.sleep(0); t.cancel("msg"); await show("plain", t); print(t.cancelled(), t.done())
    t = asyncio.create_task(never()); t.cancel(); await show("before it starts", t); print(log)
    async def at_end(): asyncio.current_task().cancel(); return 5
    await show("at the end", asyncio.create_task(at_end()))
    async def then(): asyncio.current_task().cancel(); await asyncio.sleep(0); log.append("not here")
    await show("at the next step", asyncio.create_task(then()))
    async def waits(): await asyncio.create_task(plain())
    t = asyncio.create_task(waits()); await asyncio.sleep(0.01); t.cancel(); await show("inner", t)
    try:
        async with asyncio.timeout(0.01): await asyncio.sleep(5)
    except TimeoutError as e: print("timeout", type(e.__cause__).__name__)
    r = await asyncio.gather(plain2(1), plain2(2, KeyError("g")), plain2(3), return_exceptions=True); print(r); await show("gather", asyncio.gather(plain2(1), plain2(2, KeyError("g"))))
    try:
        async with asyncio.TaskGroup() as g: a = g.create_task(plain2(1)); b = g.create_task(plain2(2, OSError("o"))); c = g.create_task(asyncio.sleep(50))
    except* OSError as e: print(e.exceptions, a.result(), c.cancelled())
async def plain2(v, e=None):
    for _ in range(v): await asyncio.sleep(0)
    if e: raise e
    return v


async def handles():
    loop = asyncio.get_running_loop(); got = []; loop.set_exception_handler(lambda l, c: got.append((clean(c["message"]), repr(c.get("exception")), sorted(c), l is loop)))
    def boom(*a): raise ValueError(a)
    h = loop.call_soon(got.append, "one"); h2 = loop.call_soon(got.append, "two"); h2.cancel(); loop.call_soon(boom, 1, 2); loop.call_soon(got.append); h3 = loop.call_soon(lambda: h4.cancel()); h4 = loop.call_soon(got.append, "four")
    print(h.cancelled(), h2.cancelled(), type(h).__name__, clean(repr(h2)), h.get_context() is not None); await asyncio.sleep(0)
    for g in got: print(g)
    got.clear(); c = contextvars.copy_context(); c.run(var.set, "inside"); loop.call_soon(lambda: got.append(var.get()), context=c); loop.call_soon(lambda: got.append(var.get())); loop.call_soon(var.set, "lost"); t = loop.call_later(0.001, got.append, "timer"); loop.call_later(0, boom); await asyncio.sleep(0.02); print(got, t.cancelled(), t.when() <= loop.time())
    for a, k in (((), {}), ((print,), {"wrong": 1})):
        try: loop.call_soon(*a, **k)
        except TypeError as e: print("TypeError")
    t = asyncio.ensure_future(plain2(0, LookupError("never retrieved"))); await asyncio.sleep(0); await asyncio.sleep(0); got.clear(); del t; import gc; gc.collect(); print(got)
    def leave(): raise SystemExit(3)
    loop.call_soon(leave); await asyncio.sleep(0); print("not reached")


async def context_and_tasks():
    async def child(): var.set("child"); await asyncio.sleep(0); return var.get()
    var.set("parent"); print(await asyncio.create_task(child()), var.get()); c = contextvars.Context(); print(await asyncio.create_task(child(), context=c), c[var]); print(await child(), var.get())
    async def current(): await asyncio.sleep(0); return asyncio.current_task().get_name()
    print(await asyncio.gather(*[asyncio.create_task(current(), name=f"n{i}") for i in range(4)]), len(asyncio.all_tasks()))
    loop = asyncio.get_running_loop(); loop.set_task_factory(asyncio.eager_task_factory); order = []
    async def eager(v, wait): order.append(v); wait and await asyncio.sleep(0); order.append(-v); return asyncio.current_task().get_name() == t.get_name() if wait else v
    t = asyncio.create_task(eager(1, False)); print(t.done(), order); t = asyncio.create_task(eager(2, True)); print(t.done(), order); print(await t, order, asyncio.current_task() is not None); loop.set_task_factory(None)
    loop.set_debug(True); print(await asyncio.create_task(child())); loop.set_debug(False)


class Loop(asyncio.SelectorEventLoop):
    count = 0
    def call_soon(self, f, *a, context=None): Loop.count += 1; return super().call_soon(f, *a, context=context)
async def few(): await asyncio.sleep(0); return await asyncio.gather(plain2(1), plain2(2))
for f in (results, futures, cancelling, context_and_tasks): print("--", f.__name__); asyncio.run(f())
print("-- handles")
try: asyncio.run(handles())
except SystemExit as e: print("left", e.code)
with asyncio.Runner(loop_factory=Loop) as r: print(r.run(few()), Loop.count)
def inside():      # a loop that runs in a generator
    yield asyncio.run(few()); yield asyncio.run(few())
print(list(inside()))
loop = asyncio.new_event_loop(); f = loop.create_future(); loop.call_soon(f.set_result, 7); print(loop.run_until_complete(f)); loop.close()
try: loop.call_soon(print)
except RuntimeError as e: print(e)
