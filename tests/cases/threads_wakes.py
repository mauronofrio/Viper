"""Threads that wait for a lock: whoever lets it go may go on working, and the others must come to their turn all the same."""
import gc, queue, signal, threading, time


# The one that wakes goes round without ever waiting.
def turn(make):
    l = make(); l.acquire(); seen = []; ready = threading.Event()
    def other():
        ready.set(); l.acquire(); seen.append(1); l.release()
    t = threading.Thread(target=other); t.start(); ready.wait(); time.sleep(.02); l.release(); n = 0
    while not seen: n += 1
    t.join(); return n > 0


print(turn(threading.Lock), turn(threading.Semaphore), [turn(threading.Lock) for _ in range(20)].count(True))
# With the collector, and with a signal, between the two.
def garbage(l, seen):
    l.release(); keep = []
    while not seen: x = []; x.append(x); keep.append(x); keep = keep[-5:]
    return len(seen)
def signalled(l, seen):
    l.release(); signal.raise_signal(signal.SIGTERM)
    while not seen: pass
    return len(seen)
hits = []; signal.signal(signal.SIGTERM, lambda *a: hits.append(1))
for f in (garbage, signalled) * 5:
    l = threading.Lock(); l.acquire(); seen = []; t = threading.Thread(target=lambda: (l.acquire(), seen.append(1))); t.start(); time.sleep(.01); print(f(l, seen), end=" "); t.join()
print(len(hits))
# Many at once, in the order of the queue.
q, out, done = queue.Queue(), [], threading.Semaphore(0)
def worker():
    while (x := q.get()) is not None: out.append(x); done.release()
ts = [threading.Thread(target=worker) for _ in range(8)]
for t in ts: t.start()
for k in range(300):
    for i in range(k % 12): q.put((k, i))
    for i in range(k % 12): done.acquire()
for t in ts: q.put(None)
for t in ts: t.join()
print(len(out), len(set(out)), q.qsize())
# A lock that nobody keeps, released to one that waits, and waits that end by themselves.
def drop():
    l = threading.Lock(); l.acquire(); r = []; t = threading.Thread(target=lambda l=l: r.append(l.acquire(timeout=5))); t.start(); time.sleep(.01); l.release(); del l; gc.collect(); t.join(); return r
print([drop() for _ in range(5)])
c = threading.Condition(); got = []
def waits(s):
    with c: got.append((s, c.wait(s)))
ts = [threading.Thread(target=waits, args=(s,)) for s in (.05, 5, 5, 5)]
for t in ts: t.start()
time.sleep(.15)
with c: c.notify(2)
for _ in range(100):
    if len(got) == 3: break
    time.sleep(.01)
print(sorted(got))
with c: c.notify_all()
for t in ts: t.join()
print(sorted(got)); b = threading.Barrier(6); z = []
def meet():
    for i in range(50): b.wait(); z.append(i)
ts = [threading.Thread(target=meet) for _ in range(6)]
for t in ts: t.start()
for t in ts: t.join()
print(z == sorted(z), len(z)); e = threading.Event(); a = []
t = threading.Thread(target=lambda: a.append(e.wait(5))); t.start(); e.set(); print(sum(i * i for i in range(10 ** 5))); t.join(); print(a)
