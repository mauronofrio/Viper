# What used to hang: tasks that wait for themselves, futures of another loop, programs run by asyncio.
import asyncio
import sys


async def itself():
    t = asyncio.current_task()
    try:
        await t
    except RuntimeError as e:
        print("RuntimeError", "Task cannot await on itself" in str(e), "<Task" in str(e))
    return repr(t).count("Task")


print(asyncio.run(itself()))


async def other_loop():
    loop = asyncio.new_event_loop()
    f = loop.create_future()
    try:
        await f
    except RuntimeError as e:
        print("RuntimeError", "attached to a different loop" in str(e))
    loop.close()

asyncio.run(other_loop())


async def programs():
    if sys.platform == "win32":
        shell, cat = ["cmd", "/c", "echo out& echo err 1>&2& exit 3"], ["findstr", "x"]
    else:
        shell, cat = ["sh", "-c", "echo out; echo err 1>&2; exit 3"], ["grep", "x"]
    p = await asyncio.create_subprocess_exec(*shell, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await p.communicate()
    print(out.split(), err.split(), p.returncode)
    p = await asyncio.create_subprocess_exec(*shell, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    print((await p.communicate())[0].split(), p.returncode)
    p = await asyncio.create_subprocess_exec(*cat, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
    print((await p.communicate(b"ax\nb\ncx\n"))[0].split(), p.returncode)
    p = await asyncio.create_subprocess_exec(*cat, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
    p.stdin.write(b"1x\n")
    await p.stdin.drain()
    p.stdin.close()
    print((await p.stdout.readline()).split(), await p.stdout.read(), await p.wait())
    for stop in ("kill", "terminate"):
        p = await asyncio.create_subprocess_exec(*cat, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        getattr(p, stop)()
        print(stop, await p.wait() != 0)
    p = await asyncio.create_subprocess_shell("echo hi", stdout=asyncio.subprocess.PIPE)
    print((await p.stdout.read()).split(), await p.wait())
    p = await asyncio.create_subprocess_exec(*cat, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
    try:
        await asyncio.wait_for(p.communicate(), 0.2) if False else await asyncio.wait_for(p.wait(), 0.2)
    except TimeoutError:
        print("timeout")
        p.kill()
        await p.wait()
    try:
        await asyncio.create_subprocess_exec("no such program at all")
    except FileNotFoundError:
        print("FileNotFoundError")

asyncio.run(asyncio.wait_for(programs(), 30))


def numbers():
    x = 1
    yield x
    yield (2,
           3)


g = numbers()
print(g.gi_frame.f_lineno - g.gi_code.co_firstlineno, g.gi_frame.f_code.co_name, g.gi_running, g.gi_suspended)
next(g)
print(g.gi_frame.f_lineno - g.gi_code.co_firstlineno, g.gi_frame.f_back, g.gi_code.co_filename == __file__ or sys.argv[0] != __file__)
print(list(g), g.gi_frame)


async def shown():
    await asyncio.sleep(0)


async def names():
    t = asyncio.create_task(shown(), name="T")
    r = repr(t)
    await t
    print(r.count("shown() running at"), "asyncio_stuck.py:" in r, repr(t).count("shown() done, defined at"), "result=None" in repr(t))

asyncio.run(names())
