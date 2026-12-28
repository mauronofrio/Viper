import threading, time, queue, sys, contextvars, _thread
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, TimeoutError as FTimeout

out = []
def work(n, *, k=1):
    for i in range(3): time.sleep(0.005 * n); out.append((n, i * k))
ts = [threading.Thread(target=work, args=(n,), kwargs={"k": 2}, name=f"w{n}") for n in range(1, 4)]
for t in ts: t.start()
print(all(t.is_alive() for t in ts), threading.active_count())
for t in ts: t.join()
print(sorted(out), [t.name for t in ts], any(t.is_alive() for t in ts), threading.active_count())

lock, total = threading.Lock(), 0
def count():
    global total
    for _ in range(20000):
        with lock: total += 1
ts = [threading.Thread(target=count) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]; print(total)

done = False                                # a waiting loop must let the others run
def spin():
    n = 0
    while not done: n += 1
    print("spin ended", n > 0)
t = threading.Thread(target=spin); t.start(); time.sleep(0.02); done = True; t.join()

q, res = queue.Queue(maxsize=2), []
def consumer():
    while (x := q.get()) is not None: res.append(x * x); q.task_done()
    q.task_done()
c = threading.Thread(target=consumer); c.start()
for i in range(10): q.put(i)
q.put(None); q.join(); c.join(); print(res)
try: q.get(timeout=0.02)
except queue.Empty: print("empty")

ev = threading.Event(); print(ev.wait(0.01)); threading.Timer(0.01, ev.set).start(); print(ev.wait(5))
cond, box = threading.Condition(), []
def producer():
    with cond: box.append("item"); cond.notify_all()
with cond:
    threading.Thread(target=producer).start(); print(cond.wait_for(lambda: box, 5))
sem = threading.BoundedSemaphore(2); print(sem.acquire(), sem.acquire(), sem.acquire(blocking=False)); sem.release(2)
try: sem.release()
except ValueError as e: print(e)
b = threading.Barrier(3); got = []
ts = [threading.Thread(target=lambda: got.append(b.wait())) for _ in range(3)]
[t.start() for t in ts]; [t.join() for t in ts]; print(sorted(got))
r = threading.RLock()
with r:
    with r: print(r.acquire(blocking=False)); r.release()
try: r.release()
except RuntimeError as e: print(e)
l = threading.Lock(); print(l.acquire(), l.acquire(False), l.acquire(timeout=0.01), l.locked()); l.release()
try: l.release()
except RuntimeError as e: print(e)

class Loc(threading.local):
    shared = "cls"
    def __init__(self, v): self.v = v
loc = Loc([1]); loc.v.append(2); loc.shared = "main"; plain = threading.local(); plain.x = 1
def tl(): print(loc.v, loc.shared, hasattr(plain, "x")); loc.v.append(9); plain.x = 5; print(plain.__dict__)
t = threading.Thread(target=tl); t.start(); t.join(); print(loc.v, loc.shared, plain.x); del plain.x; print(hasattr(plain, "x"))

var = contextvars.ContextVar("var", default="d"); var.set("main"); seen = []
t = threading.Thread(target=lambda: seen.append(var.get())); t.start(); t.join(); print(seen, var.get())
ctx = contextvars.copy_context(); print(ctx.run(lambda: (var.set("in"), var.get())[1]), var.get(), ctx[var], var in ctx, len(ctx))
tok = var.set("x"); var.reset(tok); print(var.get(), tok.old_value, tok.var is var)
try: var.reset(tok)
except RuntimeError: print("used")

def hook(a): print("hook", a.exc_type.__name__, a.exc_value, a.thread.name)
threading.excepthook = hook
def bad():
    try: raise KeyError(1)
    except KeyError: time.sleep(0.01); raise ValueError("in thread")
t = threading.Thread(target=bad, name="bad"); t.start()
try: raise OSError("mine")
except OSError: time.sleep(0.03); print(repr(sys.exc_info()[1]))
t.join()
def deep(n): return 0 if n == 0 else 1 + deep(n - 1)
def rec():
    print(deep(800))
    try: deep(5000)
    except RecursionError: print("too deep")
t = threading.Thread(target=rec); t.start(); t.join(); print(deep(800))

with ThreadPoolExecutor(max_workers=3) as ex:
    fs = [ex.submit(pow, i, 2) for i in range(6)]; print([f.result() for f in fs], sorted(f.result() for f in as_completed(fs)))
    print(list(ex.map(lambda x, y: x + y, "abc", "def"))); f = ex.submit(lambda: 1 / 0)
    try: f.result()
    except ZeroDivisionError as e: print(e)
    print(type(f.exception()).__name__, f.done()); f = ex.submit(time.sleep, 0.1)
    try: f.result(timeout=0.01)
    except FTimeout: print("timeout")
    d, nd = wait([f]); print(len(d), len(nd))
print(threading.current_thread() is threading.main_thread(), threading.current_thread().name, threading.get_ident() == threading.main_thread().ident)
try: ts[0].start()
except RuntimeError as e: print(e)
try: threading.current_thread().join()
except RuntimeError as e: print(e)
d = threading.Thread(target=time.sleep, args=(60,), daemon=True); d.start(); print(d.daemon, d.join(0.01), d.is_alive())
import atexit; atexit.register(print, "atexit last")
def late(): time.sleep(0.05); print("late thread finished")
threading.Thread(target=late).start(); _thread.start_new_thread(lambda: None, ()); print("main ends", flush=True)
