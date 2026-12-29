# os.fork() and the default way of multiprocessing on Linux
import multiprocessing as mp
import os
import sys
import threading
from multiprocessing import shared_memory

LOCAL = []


def child(q, lock):
    with lock:
        q.put((list(LOCAL), mp.current_process().name, __name__))


def main():
    if not hasattr(os, "fork"):
        return
    seen = []
    os.register_at_fork(before=lambda: seen.append("before"), after_in_child=lambda: seen.append("child"), after_in_parent=lambda: seen.append("parent"))
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.write(w, repr((seen, threading.current_thread() is threading.main_thread())).encode())
        os._exit(3)
    os.close(w)
    print(os.read(r, 1000).decode(), seen, os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
    sys.stdout.flush()
    pid = os.fork()
    if pid == 0:
        print("child leaves the usual way")
        sys.exit(4)
    print(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
    threading.Thread(target=threading.Event().wait, daemon=True).start()        # the child has only the thread that forked
    pid = os.fork()
    if pid == 0:
        t = threading.Thread(target=lambda: LOCAL.append(threading.active_count())); t.start(); t.join()
        os._exit(LOCAL[0])
    print(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]))
    LOCAL.append("inherited")
    print(mp.get_start_method())
    q, lock = mp.Queue(), mp.Lock()
    p = mp.Process(target=child, args=(q, lock), name="one")
    p.start()
    print(q.get(timeout=30)); p.join()
    with mp.Pool(2) as pool:
        print(pool.map(abs, range(-3, 3)), pool.apply(LOCAL.copy))
    m = shared_memory.SharedMemory(create=True, size=8)
    n = shared_memory.SharedMemory(name=m.name)
    m.buf[0] = 9
    print(n.buf[0], m.size); n.close(); m.close(); m.unlink()


if __name__ == "__main__":
    main()
