"""Viper programs run on one thread: locks work, starting a thread raises."""
error = RuntimeError
TIMEOUT_MAX = 4294967.0


class LockType:
    def __init__(self):
        self._n = 0

    def acquire(self, blocking=True, timeout=-1):
        if self._n:
            if blocking and timeout < 0:
                raise RuntimeError("deadlock: lock already held in a single-threaded program")
            return False
        self._n = 1
        return True

    def release(self):
        if not self._n:
            raise RuntimeError("release unlocked lock")
        self._n = 0

    def locked(self): return self._n > 0

    def __enter__(self):
        self.acquire()
        return True

    def __exit__(self, *a): self.release()


class RLock(LockType):
    def acquire(self, blocking=True, timeout=-1):
        self._n += 1
        return True

    def release(self):
        if not self._n:
            raise RuntimeError("cannot release un-acquired lock")
        self._n -= 1


allocate_lock = LockType


def get_ident(): return 1


get_native_id = get_ident


def start_new_thread(function, args, kwargs=None):
    raise NotImplementedError("threads are not supported by Viper")


class _local: pass
