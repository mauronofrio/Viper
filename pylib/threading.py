"""Single-threaded subset: synchronisation objects work, starting a thread raises."""
from _thread import LockType as Lock, RLock, get_ident, get_native_id, _local as local, TIMEOUT_MAX


class Thread:
    def __init__(self, group=None, target=None, name=None, args=(), kwargs=None, *, daemon=None):
        self.name, self.daemon, self.ident = name or "Thread-1", bool(daemon), None

    def start(self):
        raise NotImplementedError("threads are not supported by Viper")

    def is_alive(self): return False
    def join(self, timeout=None): raise RuntimeError("cannot join thread before it is started")


class _Main(Thread):
    def is_alive(self): return True


Timer = Thread
_main = _Main(name="MainThread")
_main.ident = 1


def current_thread(): return _main
def main_thread(): return _main
def active_count(): return 1
def enumerate(): return [_main]


class Event:
    def __init__(self): self._f = False
    def is_set(self): return self._f
    def set(self): self._f = True
    def clear(self): self._f = False

    def wait(self, timeout=None):
        if not self._f:
            if timeout is None:
                raise RuntimeError("deadlock: waiting for an event in a single-threaded program")
            import time
            time.sleep(timeout)
        return self._f


class Condition:
    def __init__(self, lock=None):
        self._lock = lock or RLock()
        self.acquire, self.release = self._lock.acquire, self._lock.release

    def __enter__(self): return self._lock.__enter__()
    def __exit__(self, *a): return self._lock.__exit__(*a)
    def notify(self, n=1): pass
    def notify_all(self): pass

    def wait(self, timeout=None):
        if timeout is None:
            raise RuntimeError("deadlock: waiting on a condition in a single-threaded program")
        return False


class Semaphore:
    def __init__(self, value=1): self._v = value

    def acquire(self, blocking=True, timeout=None):
        if self._v:
            self._v -= 1
            return True
        if blocking and timeout is None:
            raise RuntimeError("deadlock: semaphore exhausted in a single-threaded program")
        return False

    def release(self, n=1): self._v += n
    def __enter__(self): return self.acquire()
    def __exit__(self, *a): self.release()


BoundedSemaphore = Semaphore
