"""many small programs of locks in which a lost wake-up would hang: what is printed has to be complete"""
import threading, queue, time, random
def ping(n):
    a, b = threading.Lock(), threading.Lock(); b.acquire(); out = []
    def other():
        for i in range(n): b.acquire(); out.append(i); a.release()
    t = threading.Thread(target=other); t.start()
    for i in range(n): a.acquire(); b.release()
    t.join(); return len(out)
def many(k, n):
    q = queue.Queue(3); r = queue.Queue(); ts = [threading.Thread(target=lambda: [r.put(x * 2) for x in iter(q.get, None)]) for _ in range(k)]
    for t in ts: t.start()
    for i in range(n): q.put(i)
    for _ in ts: q.put(None)
    for t in ts: t.join()
    return sum(r.get() for _ in range(n))
def cond(k, n):
    c = threading.Condition(); turn = [0]
    def run(i):
        for _ in range(n):
            with c:
                while turn[0] % k != i: c.wait()
                turn[0] += 1; c.notify_all()
    ts = [threading.Thread(target=run, args=(i,)) for i in range(k)]
    for t in ts: t.start()
    for t in ts: t.join()
    return turn[0]
def bar(k, n):
    b = threading.Barrier(k); s = threading.Semaphore(2); hits = []
    def run():
        for _ in range(n):
            b.wait()
            with s: hits.append(1)
    ts = [threading.Thread(target=run) for _ in range(k)]
    for t in ts: t.start()
    for t in ts: t.join()
    return len(hits)
def busy():      # the releasing thread goes on calculating for long
    l = threading.Lock(); l.acquire(); when = []; t = threading.Thread(target=lambda: (l.acquire(), when.append(time.perf_counter()))); t.start(); time.sleep(.05)
    t0 = time.perf_counter(); l.release(); x = 0
    while time.perf_counter() - t0 < .5: x += 1
    t.join(); return when[0] - t0 < .1
def soon(): l = threading.Lock(); l.acquire(); return l.acquire(timeout=.02), l.acquire(False), threading.Event().wait(.02)
for i in range(6): print(ping(20000), many(8, 4000), cond(6, 400), bar(7, 300), busy(), soon(), flush=True)
