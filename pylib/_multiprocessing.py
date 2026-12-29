"""CPython's _multiprocessing: the semaphore that processes share."""
import sys
from _thread import get_ident

import _mp

_WIN = sys.platform == "win32"


class SemLock:
    SEM_VALUE_MAX = 0x7FFFFFFF if _WIN else _mp.sem_max

    def __new__(cls, kind, value, maxvalue, name, unlink):
        if kind not in (0, 1):
            raise ValueError("unrecognized kind")
        if _WIN:
            return cls._make(_mp.sem_new(value, maxvalue), kind, maxvalue, None)
        return cls._make(_mp.sem_new(name, value, unlink), kind, maxvalue, None if unlink else name)

    def __init__(self, kind=0, value=0, maxvalue=0, name=None, unlink=False): pass

    @classmethod
    def _make(cls, handle, kind, maxvalue, name):
        self = object.__new__(cls)
        self.handle, self.kind, self.maxvalue, self.name, self._n, self._owner = handle, kind, maxvalue, name, 0, 0
        return self

    @classmethod
    def _rebuild(cls, handle, kind, maxvalue, name, /):
        return cls._make(handle if name is None else _mp.sem_open(name), kind, maxvalue, name)

    def acquire(self, block=True, timeout=None):
        if self.kind == 0 and self._is_mine():
            self._n += 1
            return True
        if _WIN:
            t = 0 if not block else 0xFFFFFFFF if timeout is None else max(timeout, 0) * 1000.0
            if block and timeout is not None:
                if t >= 0.5 * 0xFFFFFFFF:
                    raise OverflowError("timeout is too large")
                t = int(t + 0.5)
        else:
            t = 0 if not block else timeout
        if not _mp.sem_wait(self.handle, t):
            return False
        self._owner = get_ident()
        self._n += 1
        return True

    def release(self):
        if self.kind == 0:
            if not self._is_mine():
                raise AssertionError("attempt to release recursive lock not owned by thread")
            if self._n > 1:
                self._n -= 1
                return
        elif not _WIN and _mp.sem_value(self.handle) >= self.maxvalue:
            raise ValueError("semaphore or lock released too many times")
        if not _mp.sem_post(self.handle):
            raise ValueError("semaphore or lock released too many times")
        self._n -= 1

    def __enter__(self): return self.acquire(True, None)
    def __exit__(self, exc_type=None, exc_value=None, exc_tb=None, /): self.release()
    def _count(self): return self._n
    def _is_mine(self): return self._n > 0 and self._owner == get_ident()
    def _get_value(self): return _mp.sem_value(self.handle)
    def _is_zero(self): return _mp.sem_value(self.handle) == 0
    def _after_fork(self): self._n = 0

    def __del__(self):
        if self.handle:
            _mp.sem_close(self.handle)


SemLock.__module__ = "_multiprocessing"
flags = {} if _WIN else {"HAVE_SEM_OPEN": 1, "HAVE_SEM_TIMEDWAIT": 1}


def sem_unlink(name, /):
    if not _WIN:
        _mp.sem_unlink(name)


def _sock(handle):
    import socket
    return socket.socket(fileno=handle)


def closesocket(handle, /): _sock(handle).close()


def recv(handle, size, /):
    s = _sock(handle)
    try:
        return s.recv(size)
    finally:
        s.detach()


def send(handle, buf, /):
    s = _sock(handle)
    try:
        return s.send(buf)
    finally:
        s.detach()
