import asyncio, time, contextvars, sys, functools
async def say(d, x): await asyncio.sleep(d); return x
async def main():
    print(await asyncio.gather(say(.03, 1), say(.01, 2), say(.02, 3)))
    t = asyncio.create_task(say(.01, "task"), name="T"); print(t.get_name(), t.done()); print(await t, t.done(), t.result())
    t = asyncio.create_task(say(10, 0)); await asyncio.sleep(0); t.cancel("why")
    try: await t
    except asyncio.CancelledError as e: print("cancelled", e, t.cancelled())
    try: await asyncio.wait_for(say(5, 0), .01)
    except asyncio.TimeoutError as e: print("timeout", type(e).__name__)
    try:
        async with asyncio.timeout(.01): await asyncio.sleep(5)
    except TimeoutError: print("timeout cm")
    r = await asyncio.gather(say(0, 1), asyncio.wait_for(say(5, 0), .01), return_exceptions=True); print(r)
    d, p = await asyncio.wait([asyncio.ensure_future(say(.001 + i / 5, i)) for i in range(3)], return_when=asyncio.FIRST_COMPLETED); print(len(d), len(p)); [x.cancel() for x in p]
    for f in asyncio.as_completed([say(.03, "c"), say(.01, "a"), say(.02, "b")]): print(await f, end=" ")
    print()
    q = asyncio.Queue(2); out = []
    async def prod():
        for i in range(6): await q.put(i)
        await q.put(None)
    async def cons():
        while (x := await q.get()) is not None: out.append(x); await asyncio.sleep(0)
    await asyncio.gather(prod(), cons()); print(out)
    lock, order = asyncio.Lock(), []
    async def crit(n):
        async with lock: order.append(n); await asyncio.sleep(.001); order.append(n)
    await asyncio.gather(*map(crit, range(3))); print(order)
    ev = asyncio.Event(); asyncio.get_running_loop().call_later(.01, ev.set); await ev.wait(); print("event", ev.is_set())
    sem, peak, now = asyncio.Semaphore(2), 0, 0
    async def limited():
        nonlocal peak, now
        async with sem: now += 1; peak = max(peak, now); await asyncio.sleep(.001); now -= 1
    await asyncio.gather(*(limited() for _ in range(6))); print("peak", peak)
    c = asyncio.Condition(); box = []
    async def waiter():
        async with c: await c.wait_for(lambda: box); return box[0]
    w = asyncio.create_task(waiter()); await asyncio.sleep(0)
    async with c: box.append("go"); c.notify_all()
    print(await w)
    async with asyncio.TaskGroup() as tg: a = tg.create_task(say(.01, "A")); b = tg.create_task(say(0, "B"))
    print(a.result(), b.result())
    async def boom(): raise ValueError("boom")
    try:
        async with asyncio.TaskGroup() as tg: tg.create_task(boom()); s = tg.create_task(say(5, 0))
    except ExceptionGroup as e: print(e, e.exceptions, s.cancelled())
    t = asyncio.create_task(boom())
    try: await t
    except ValueError as e: print("raised", e, repr(t.exception()))
    f = asyncio.get_running_loop().create_future(); asyncio.get_running_loop().call_soon(f.set_result, 5); print(await f)
    print(await asyncio.to_thread(lambda a: (time.sleep(.01), a)[1], "thread")); print(await asyncio.get_running_loop().run_in_executor(None, functools.partial(pow, 2, 5)))
    v = contextvars.ContextVar("v", default=0); v.set(1)
    async def sub(): x = v.get(); v.set(9); return x
    print(await asyncio.create_task(sub()), v.get())
    async def nested():
        try: await asyncio.sleep(5)
        except asyncio.CancelledError: print("cleanup start"); await asyncio.sleep(.001); print("cleanup end"); raise
        finally: print("finally")
    t = asyncio.create_task(nested()); await asyncio.sleep(.001); t.cancel(); print(await asyncio.gather(t, return_exceptions=True))
    sh = asyncio.shield(inner := asyncio.create_task(say(.01, "shielded"))); sh.cancel(); print(await inner)
    async def ag():
        try:
            for i in range(9): await asyncio.sleep(0); yield i
        finally: await asyncio.sleep(0); print("ag closed")
    async for x in ag():
        if x == 2: break
    del x; print([x async for x in ag() if x > 6])
    print(len(asyncio.all_tasks()) >= 1, asyncio.current_task().get_name()[:4], asyncio.iscoroutinefunction(say)); return "done"
print(asyncio.run(main()))
loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop); print(loop.run_until_complete(say(0, "loop")), loop.is_running()); loop.close(); print(loop.is_closed())
try: asyncio.get_running_loop()
except RuntimeError as e: print(e)
with asyncio.Runner() as r: print(r.run(say(0, 1)), r.run(say(0, 2)))
async def bad(): raise KeyError("k")
try: asyncio.run(bad())
except KeyError as e: print("run raised", e)
async def many(): return sum(await asyncio.gather(*(say(0, i) for i in range(2000))))
print(asyncio.run(many()))
