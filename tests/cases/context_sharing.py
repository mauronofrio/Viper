# contextvars: copies share their variables until one of them changes something
import asyncio
import contextvars
import threading

a, b, c = contextvars.ContextVar("a"), contextvars.ContextVar("b", default="none"), contextvars.ContextVar("c")
def show(x): return {v.name: x[v] for v in (a, b, c) if v in x}
t0 = a.set(1)
one = contextvars.copy_context(); two = one.copy(); three = contextvars.copy_context()
t1 = a.set(2); b.set("main")
print(show(one), show(two), show(three), a.get(), b.get(), t0.old_value is contextvars.Token.MISSING, t1.old_value, t1.var is a)
def change(x, *more, key=None): c.set(x); t = a.set(x); inner = contextvars.copy_context(); a.reset(t); return a.get(), show(inner), more, key
print(one.run(change, "in one", 5, key="k"), show(one), show(two), show(contextvars.copy_context()))
print(two.run(lambda: two.copy().run(change, "deeper")), show(two))
it = iter(one); next(it); one.run(b.set, "while iterating"); print(len(one), len(two), one == two, two == three, two.items() == three.items(), sorted(v.name for v in one))
a.reset(t1); print(a.get(), show(three), show(one))
for f in (lambda: a.reset(t1), lambda: one.run(a.reset, a.set(5)), lambda: b.reset(a.set(6)), lambda: one.run(one.run, print), lambda: c.get(), lambda: one["a"], lambda: one[contextvars.ContextVar("z")], lambda: one.run(), lambda: a.set(), lambda: a.set(1, 2), lambda: a.set(value=3), lambda: contextvars.copy_context(1), lambda: one.run(lambda: 1 / 0)):
    try: print("ok", f())
    except Exception as e: print(type(e).__name__, str(e).split(" at 0x")[0])
print(one.run(a.get), a.get(), c.get("given"), repr(t1)[:12])
def g():
    a.set("gen"); yield a.get()
    yield a.get()
x = g(); print(three.run(next, x), a.get(), next(x), show(three))
threading.Thread(target=lambda: print(a.get("fresh"), len(contextvars.copy_context()), a.set(9).old_value, a.get())).start()
async def job(n):
    a.set(n); await asyncio.sleep(0); r = a.get(); await asyncio.sleep(0)
    return r, a.get(), await asyncio.create_task(inner(n))
async def inner(n): old = a.get(); a.set(-n); return old, a.get()
async def main():
    r = await asyncio.gather(*map(job, range(1, 4))); loop = asyncio.get_running_loop(); f = loop.create_future()
    loop.call_soon(lambda: f.set_result((a.get(), b.get())), context=two); return r, await f, a.get()
print(asyncio.run(main()), a.get())
