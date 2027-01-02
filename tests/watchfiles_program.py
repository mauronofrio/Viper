"""watchfiles in a program, for test_packages.py: everything happens in a temporary folder. What is printed does not depend on how the events were grouped."""
import asyncio
import logging
import multiprocessing
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

from watchfiles import BaseFilter, Change, DefaultFilter, PythonFilter, arun_process, awatch, run_process, watch
from watchfiles._rust_notify import RustNotify, WatchfilesRustInternalError


def shown(f, *a, **k):
    try:
        return f(*a, **k)
    except BaseException as e:
        return type(e).__name__, str(e), getattr(e, "__notes__", None)


def gather(watcher, root, *wanted, seconds=20):
    """The changes until the wanted ones are there, and those of a short while after."""
    got, end = set(), time.monotonic() + seconds
    while not set(wanted) <= {p for _, p in got} and time.monotonic() < end:
        r = watcher.watch(400, 50, 300, None)
        if isinstance(r, set):
            got |= {(c, os.path.relpath(p, root).replace("\\", "/")) for c, p in r}
    r = watcher.watch(200, 50, 200, None)
    if isinstance(r, set):
        got |= {(c, os.path.relpath(p, root).replace("\\", "/")) for c, p in r}
    return sorted((c, p) for c, p in got if not os.path.isdir(os.path.join(root, p)) or c != 2)      # when a folder counts as modified depends on the disk


def native(root):
    print("-- events")
    for polling in (False, True):
        w = RustNotify([str(root)], False, polling, 20, True, False)
        print(type(w).__name__, w.__enter__() is w, repr(w).splitlines()[0])
        (root / "a.txt").write_text("one")
        (root / "caf\u00e9 \u4f60\u597d \U0001f600.txt").write_text("x")
        print(gather(w, root, "a.txt", "caf\u00e9 \u4f60\u597d \U0001f600.txt"))
        os.utime(root / "a.txt", (2e9, 2e9))
        print(gather(w, root, "a.txt"))
        (root / "sub" / "deep").mkdir(parents=True)
        print([x for x in gather(w, root, "sub") if x[1] == "sub"])      # on Linux sub/deep may be there before anyone looks into sub
        time.sleep(0.2)
        (root / "sub" / "deep" / "b.py").write_text("b")
        print(gather(w, root, "sub/deep/b.py")[-1])
        (root / "sub").rename(root / "moved")
        print([x for x in gather(w, root, "sub", "moved") if x[1] in ("sub", "moved")])
        time.sleep(0.2)
        (root / "moved" / "deep" / "c.py").write_text("c")
        print([x for x in gather(w, root, "moved/deep/c.py") if x[1].endswith("c.py")])
        (root / "a.txt").unlink()
        print(gather(w, root, "a.txt"))
        for p in ("moved/deep/b.py", "moved/deep/c.py"):
            (root / p).unlink()
        os.removedirs(root / "moved" / "deep")
        next(root.glob("caf*")).unlink()
        print(gather(w, root, "moved", "moved/deep", "moved/deep/b.py"))
        print(w.watch(100, 10, 50, None), w.watch(100, 10, 5000, type("E", (), {"is_set": lambda self: True})()))
        print(w.close(), repr(w), shown(w.watch, 1, 1, 1, None))

    print("-- one level, one file, several paths")
    (root / "x").mkdir()
    (root / "y").mkdir()
    (root / "x" / "in").mkdir()
    (root / "one").write_text("1")
    for polling in (False, True):
        with RustNotify([str(root / "x")], False, polling, 20, False, False) as w:
            (root / "x" / "in" / "no").write_text("")
            (root / "x" / "yes").write_text("")
            print(gather(w, root, "x/yes"))
        with RustNotify([str(root / "one"), str(root / "y")], False, polling, 20, True, False) as w:
            (root / "two").write_text("2")
            os.utime(root / "one", (2e9 + polling, 2e9 + polling))
            (root / "y" / "n").write_text("")
            print(gather(w, root, "one", "y/n"))
        for p in ("two", "y/n", "x/yes", "x/in/no"):
            (root / p).unlink()

    print("-- a watcher made by a thread that is over; many files")
    box = []
    t = threading.Thread(target=lambda: box.append(RustNotify([str(root)], False, False, 0, True, False)))
    t.start()
    t.join()
    time.sleep(0.1)
    for i in range(300):
        (root / f"f{i}").write_text("")
        if i % 50 == 0:
            time.sleep(0.05)
    got = gather(box[0], root, *(f"f{i}" for i in range(300)))
    print(len(got), {c for c, _ in got})
    for i in range(300):
        (root / f"f{i}").unlink()

    print("-- errors")
    here, no = str(root), str(root / "missing")
    for a in ([[no], False, True, 50, True, False], [[no], False, True, 50, True, True], [here, False, False, 1, True, True], [[1], False, False, 1, True, True], [7, False, False, 1, True, True],
              [[here], 0, False, 1, True, True], [[here], False, None, 1, True, True], [[here], False, False, -1, True, True], [[here], False, False, "a", True, True], [[here], False, False, 1 << 70, True, True], [[here]], []):
        print(shown(RustNotify, *a))
    print(shown(RustNotify, [no], False, False, 50, True, False)[0], type(RustNotify([here, no], False, False, 50, True, True)).__name__)
    w = RustNotify([here], False, False, 50, True, False)
    for a in ([1, 1, 1, 5], [-1, 1, 1, None], [1, 1.5, 1, None], [1, 1, 1], [100, 1, 500, type("E", (), {"is_set": 123})()], [1, 1, 99, type("E", (), {"is_set": lambda self: 1 // 0})()]):
        print(shown(w.watch, *a))
    print(WatchfilesRustInternalError.__mro__[1:3], WatchfilesRustInternalError("x"))


def later(seconds, f, *a):
    t = threading.Timer(seconds, f, a)
    t.daemon = True
    t.start()


def generators(root):
    print("-- watch")
    (root / "n.py").unlink(missing_ok=True)
    stop = threading.Event()
    later(2, (root / "n.py").write_text, "1")
    for changes in watch(root, stop_event=stop, debounce=300, step=50):
        print(sorted((c.raw_str(), type(c).__name__, os.path.basename(p)) for c, p in changes))
        stop.set()
    print([c for c, _ in zip(watch(str(root), rust_timeout=50, yield_on_timeout=True), range(2))])
    later(2, (root / "n.txt").write_text, "1")
    later(2.3, (root / "n.pyc").write_text, "1")
    later(2.6, (root / "m.py").write_text, "1")
    first = next(watch(root, watch_filter=PythonFilter(), debounce=300, force_polling=True, poll_delay_ms=20))
    print(sorted((c.name, os.path.basename(p)) for c, p in first if c == Change.added))
    print(type(shown(next, watch(root / "missing"))).__name__)

    print("-- filters")

    class Web(BaseFilter):
        ignore_dirs = ("node_modules",)
        ignore_entity_patterns = (r"\.swp$",)
        ignore_paths = (str(root / "secret"),)

    for f in (DefaultFilter(), PythonFilter(extra_extensions=(".toml",)), Web(), DefaultFilter(ignore_dirs=(), ignore_entity_patterns=("x$",), ignore_paths=[root / "a"])):
        print(repr(f).split("(")[0], [f(Change.added, str(root / p)) for p in ("a", "a.py", "a.pyc", "b.toml", "x.swp", "node_modules/a.py", ".git/x", "secret/b", "__pycache__/q.py", "a/b.py")])

    print("-- awatch")

    async def main():
        (root / "z").unlink(missing_ok=True)
        stop, seen = asyncio.Event(), []

        async def work():
            await asyncio.sleep(2)
            (root / "z").write_text("z")

        task = asyncio.create_task(work())
        async for changes in awatch(root, stop_event=stop, debounce=300, rust_timeout=200):
            seen += sorted((c.name, os.path.basename(p)) for c, p in changes)
            stop.set()
        await task
        print(seen)

        async def forever():
            async for _ in awatch(root, rust_timeout=100):
                pass

        task = asyncio.create_task(forever())
        await asyncio.sleep(0.2)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            print("cancelled")

    asyncio.run(main())


def worker(path, word):
    with open(path, "a") as f:
        f.write(word + "\n")
    time.sleep(60)


def until(f, seconds=60):
    end = time.monotonic() + seconds
    while not f() and time.monotonic() < end:
        time.sleep(0.05)
    return f()


def lines(path):
    return path.read_text().splitlines() if path.exists() else []


def processes(root):
    print("-- run_process")
    out, folder = root / "out", root / "watched"
    folder.mkdir()

    def touch():
        until(lambda: lines(out))
        time.sleep(2)
        (folder / "a.py").write_text("")

    class Enough(Exception):
        pass

    def callback(changes):
        print(sorted((c.name, os.path.basename(p)) for c, p in changes if c == Change.added))
        raise Enough

    threading.Thread(target=touch, daemon=True).start()
    n = None
    try:
        n = run_process(folder, target=worker, args=(str(out), "hello"), callback=callback, debounce=300, grace_period=0)
    except Enough:
        print("enough")
    print(n, lines(out))
    for p in multiprocessing.active_children():
        p.terminate()
        p.join()

    async def main():
        (folder / "a.py").unlink()
        out.unlink()
        again = []

        async def callback(changes):
            again.append(sorted((c.name, os.path.basename(p)) for c, p in changes if c == Change.added))

        async def touch():
            while not lines(out):
                await asyncio.sleep(0.05)
            await asyncio.sleep(2)
            (folder / "b.py").write_text("")
            while len(lines(out)) < 2:
                await asyncio.sleep(0.05)
            task.cancel()

        task = asyncio.create_task(arun_process(folder, target=worker, args=(str(out), "again"), callback=callback, debounce=300))
        helper = asyncio.create_task(touch())
        try:
            await task
        except asyncio.CancelledError:
            pass
        await helper
        print(again, lines(out))

    asyncio.run(main())
    for p in multiprocessing.active_children():
        p.terminate()
        p.join()


if __name__ == "__main__":
    guard = threading.Timer(300, lambda: (print("nothing happens any more", flush=True), os._exit(3)))      # a change that came before the watcher would be waited for for ever
    guard.daemon = True
    guard.start()
    logging.basicConfig(level=logging.ERROR, stream=sys.stdout)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for part in (native, generators, processes):
            place = Path(os.path.realpath(tmp)) / part.__name__
            place.mkdir()
            part(place)
