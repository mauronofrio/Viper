"""The loop that runs is that of the thread."""
import asyncio
import threading


def now():
    try:
        return asyncio.get_running_loop()
    except RuntimeError as e:
        return str(e)


async def main(n, gate):
    loop = asyncio.get_running_loop()
    for _ in range(3):
        await asyncio.sleep(0.001)
        assert now() is loop and asyncio.events._get_running_loop() is loop
    gate.wait(20)
    await asyncio.sleep(0)
    assert await asyncio.to_thread(now) == "no running event loop"
    assert now() is loop
    return n, loop


def run(n, gate, out):
    assert now() == "no running event loop"
    out.append(asyncio.run(main(n, gate)))
    assert now() == "no running event loop"


gate, out = threading.Barrier(3), []
threads = [threading.Thread(target=run, args=(i, gate, out)) for i in range(2)]
for t in threads: t.start()
run(2, gate, out)
for t in threads: t.join()
print(sorted(n for n, _ in out), len({id(x) for _, x in out}), now(), asyncio._get_running_loop())


async def inside():
    try:
        asyncio.run(outside := main(1, None))
    except RuntimeError as e:
        outside.close()
        print(e)
    loop = asyncio.get_running_loop()
    asyncio._set_running_loop(None)
    print(now())
    asyncio._set_running_loop(loop)
    return now() is loop
print(asyncio.run(inside()))
