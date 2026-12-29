# multiprocessing: the program starts copies of itself, that run its functions
import concurrent.futures as cf
import multiprocessing as mp
import os
import sys
from multiprocessing import shared_memory

STATE = ["top"]


class Point:
    def __init__(self, x): self.x = x
    def __eq__(self, o): return self.x == o.x
    def double(self): return Point(self.x * 2)


class Mine(mp.Process):
    def __init__(self, conn):
        super().__init__(name="mine")
        self.conn = conn

    def run(self):
        self.conn.send((self.name, mp.current_process().name, os.getppid() == mp.parent_process().pid, __name__, Point.__module__, STATE))
        self.conn.send_bytes(b"x" * 100000)
        self.conn.close()


def square(x): return x * x
def bad(x): raise ValueError(f"no {x}")
def init(v): STATE.append(v)
def state(_): return list(STATE)
def add(lock, n, arr):
    for i in range(50):
        with lock:
            n.value += 1
            arr[i % 3] += 1


def leave(code): sys.exit(code)
def waits(e, q): q.put(e.wait(20))
def meet(b, q): q.put(b.wait() >= 0)
def consume(q, out):
    while (x := q.get()) is not None:
        out.put(x * 2)
        q.task_done()
    q.task_done()


def share(name): 
    m = shared_memory.SharedMemory(name=name)
    m.buf[1] = m.buf[0] + 1
    m.close()


def managed(d, l):
    d["child"] = Point(5)
    l.append(len(l))


def main():
    a, b = mp.Pipe()
    p = Mine(b)
    print(p.is_alive(), p.exitcode, p.daemon)
    p.start()
    b.close()
    print(a.recv(), len(a.recv_bytes()))
    try:
        a.recv()
    except EOFError:
        print("closed")
    p.join()
    print(p.exitcode, p.is_alive())

    lock, n, arr = mp.Lock(), mp.Value("i", 0), mp.Array("d", 3)
    ps = [mp.Process(target=add, args=(lock, n, arr)) for _ in range(3)]
    for p in ps: p.start()
    for p in ps: p.join()
    print(n.value, arr[:])

    p = mp.Process(target=leave, args=(7,))
    p.start(); p.join()
    print(p.exitcode)

    e, q = mp.Event(), mp.Queue()
    p = mp.Process(target=waits, args=(e, q), daemon=True)
    p.start(); e.set()
    print(q.get(timeout=30)); p.join()
    bar = mp.Barrier(3)
    ps = [mp.Process(target=meet, args=(bar, q)) for _ in range(2)]
    for p in ps: p.start()
    bar.wait(30)
    print(q.get(timeout=30), q.get(timeout=30))
    for p in ps: p.join()

    j = mp.JoinableQueue()
    p = mp.Process(target=consume, args=(j, q))
    p.start()
    for i in range(5): j.put(i)
    j.put(None); j.join()
    print([q.get(timeout=30) for _ in range(5)]); p.join()

    with mp.Pool(2, init, ("ready",)) as pool:
        print(pool.map(square, range(8)), pool.starmap(pow, [(2, 3), (3, 2)]), pool.map(str.upper, ["a"]), pool.apply(Point(4).double) == Point(8))
        print(list(pool.imap(square, range(4))), sorted(pool.imap_unordered(square, range(4), 2)))
        print(pool.apply(state, (0,)))
        r = pool.apply_async(bad, (3,))
        try:
            r.get(30)
        except ValueError as x:
            print("raised", x, type(x.__cause__).__name__)
    with cf.ProcessPoolExecutor(2) as ex:
        print(list(ex.map(square, range(6))), ex.submit(sum, [1, 2, 3]).result(30), ex.submit(bad, 1).exception(30))

    m = shared_memory.SharedMemory(create=True, size=16)
    m.buf[0] = 41
    p = mp.Process(target=share, args=(m.name,))
    p.start(); p.join()
    print(m.buf[1]); m.close(); m.unlink()

    with mp.Manager() as man:
        d, l = man.dict(a=1), man.list([1])
        p = mp.Process(target=managed, args=(d, l))
        p.start(); p.join()
        print(sorted(d), d["child"].x, l[:], len(l))

    p = mp.Process(target=waits, args=(mp.Event(), q))
    p.start(); p.terminate(); p.join()
    print(p.exitcode == -15)
    s = mp.BoundedSemaphore(1)
    try:
        s.release()
    except ValueError as x:
        print(x)
    r = mp.RLock()
    print(r.acquire(), r.acquire(), r.release(), r.release())
    try:
        r.release()
    except AssertionError as x:
        print(x)
    print(mp.active_children(), mp.get_start_method() in mp.get_all_start_methods(), mp.cpu_count() == os.cpu_count())


if __name__ == "__main__":
    mp.set_start_method("spawn")
    main()
