"""Threads over the native module _lock. One thread at a time runs Python code, as in CPython."""
import sys
import weakref

import _lock

error = RuntimeError
TIMEOUT_MAX = 4294967.0


def get_ident(): return _lock.ident()
def get_native_id(): return _lock.native_id()


_main_ident = get_ident()


def _seconds(blocking, timeout):
    if not isinstance(timeout, (int, float)):
        raise TypeError(f"'{type(timeout).__name__}' object cannot be interpreted as an integer")
    if not blocking:
        if timeout != -1:
            raise ValueError("can't specify a timeout for a non-blocking call")
        return 0
    if timeout < 0 and timeout != -1:
        raise ValueError("timeout value must be a non-negative number")
    if timeout > TIMEOUT_MAX:
        raise OverflowError("timeout value is too large")
    return timeout


class lock:
    def __init__(self): self._l = _lock.new()

    def acquire(self, blocking=True, timeout=-1):
        return _lock.acquire(self._l, -1 if blocking is True and timeout == -1 else _seconds(blocking, timeout))

    def release(self):
        if not _lock.release(self._l):
            raise RuntimeError("release unlocked lock")

    def locked(self): return _lock.locked(self._l)
    def _at_fork_reinit(self): self._l = _lock.new()
    def __enter__(self): return _lock.acquire(self._l, -1)
    def __exit__(self, *a): self.release()
    def __repr__(self): return f"<{'locked' if self.locked() else 'unlocked'} _thread.lock object at 0x{id(self):016X}>"


LockType = allocate_lock = allocate = lock


class RLock:
    def __init__(self): self._l, self._owner, self._count = _lock.new(), 0, 0

    def acquire(self, blocking=True, timeout=-1):
        me = _lock.ident()
        if self._owner == me:
            self._count += 1
            return True
        if not _lock.acquire(self._l, -1 if blocking is True and timeout == -1 else _seconds(blocking, timeout)):
            return False
        self._owner, self._count = me, 1
        return True

    def release(self):
        if self._owner != _lock.ident():
            raise RuntimeError("cannot release un-acquired lock")
        self._count -= 1
        if not self._count:
            self._owner = 0
            _lock.release(self._l)

    def __enter__(self): return self.acquire()
    def __exit__(self, *a): self.release()
    def _is_owned(self): return self._owner == _lock.ident()
    def _recursion_count(self): return self._count if self._is_owned() else 0
    def _at_fork_reinit(self): self.__init__()

    def _release_save(self):
        if not self._count:
            raise RuntimeError("cannot release un-acquired lock")
        state, self._owner, self._count = (self._count, self._owner), 0, 0
        _lock.release(self._l)
        return state

    def _acquire_restore(self, state):
        _lock.acquire(self._l, -1)
        self._count, self._owner = state

    def __repr__(self):
        return (f"<{'locked' if self._count else 'unlocked'} _thread.RLock object owner={self._owner} "
                f"count={self._count} at 0x{id(self):016X}>")


_count_running = 0
_at_end = []                    # called by every thread when it ends


def _count(): return _count_running


class _ThreadHandle:
    def __init__(self, ident=None): self.ident, self._done, self._running = ident, False, _lock.new()

    def is_done(self): return self._done

    def _set_done(self):
        if not self._done:
            self._done = True
            _lock.release(self._running)

    def join(self, timeout=None):
        if self.ident is None:
            raise RuntimeError("thread not started")
        if not self._done and self.ident == _lock.ident():
            raise RuntimeError("Cannot join current thread")
        if not self._done and _lock.acquire(self._running, -1 if timeout is None or timeout < 0 else timeout):
            _lock.release(self._running)


def _make_thread_handle(ident):
    h = _ThreadHandle(ident)
    _lock.acquire(h._running, 0)
    return h


_joinable = {}                  # threads that the program waits for before it ends


def _launch(run, handle, daemon):
    global _count_running
    started = _lock.new()
    _lock.acquire(started, 0)
    _lock.acquire(handle._running, 0)

    def body():
        global _count_running
        handle.ident = _lock.ident()
        if not daemon:
            _joinable[handle.ident] = handle
        _lock.release(started)
        try:
            run()
        finally:
            for f in _at_end:
                f()
            _count_running -= 1
            handle._set_done()
            _joinable.pop(handle.ident, None)

    _count_running += 1
    try:
        _lock.start(body)
    except BaseException:
        _count_running -= 1
        raise
    _lock.acquire(started, -1)
    return handle


def start_joinable_thread(function, handle=None, daemon=True):
    if handle is None:
        handle = _ThreadHandle()
    elif handle.ident is not None:
        raise RuntimeError("thread already started")
    return _launch(function, handle, daemon)


def start_new_thread(function, args, kwargs={}, /):
    if not callable(function):
        raise TypeError("first arg must be callable")
    if not isinstance(args, tuple):
        raise TypeError("2nd arg must be a tuple")

    def run():
        try:
            function(*args, **kwargs)
        except SystemExit:
            pass
        except BaseException as e:
            print(f"Exception ignored in thread started by: {function!r}\n{type(e).__name__}: {e}", file=sys.stderr)

    return _launch(run, _ThreadHandle(), True).ident


start_new = start_new_thread


def exit(): raise SystemExit


exit_thread = exit


def interrupt_main(signum=2):
    raise NotImplementedError("Viper cannot interrupt the main thread from another one")


def _shutdown():
    while _joinable:
        for h in list(_joinable.values()):
            h.join()


def daemon_threads_allowed(): return True
def _get_main_thread_ident(): return _main_ident
def _is_main_interpreter(): return True


_stack = 0


def stack_size(size=0, /):
    """Every thread has a large stack: the size asked for is only remembered."""
    global _stack
    if size and size < 32768:
        raise ValueError(f"size not valid: {size} bytes")
    old, _stack = _stack, size
    return old


_locals = []                    # weak references to every _local


def _forget():
    me = _lock.ident()
    for r in list(_locals):
        o = r()
        if o is None:
            if r in _locals:
                _locals.remove(r)
        else:
            object.__getattribute__(o, "_threads_").pop(me, None)


_at_end.append(_forget)


class _local:
    """Attributes with a separate value in each thread."""

    def __new__(cls, /, *args, **kw):
        if (args or kw) and cls.__init__ is object.__init__:
            raise TypeError("Initialization arguments are not supported")
        self = object.__new__(cls)
        object.__setattr__(self, "_threads_", {_lock.ident(): {}})
        object.__setattr__(self, "_args_", (args, kw))
        _locals.append(weakref.ref(self))
        return self

    def __getattribute__(self, name):
        d = _values(self)
        if name in d:
            return d[name]
        return d if name == "__dict__" else object.__getattribute__(self, name)

    def __setattr__(self, name, value):
        if name == "__dict__":
            raise AttributeError(f"'{type(self).__name__}' object attribute '__dict__' is read-only")
        _values(self)[name] = value

    def __delattr__(self, name):
        d = _values(self)
        if name not in d:
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        del d[name]


def _values(o):
    threads = object.__getattribute__(o, "_threads_")
    me = _lock.ident()
    d = threads.get(me)
    if d is None:
        d = threads[me] = {}
        cls = type(o)
        if cls is not _local:
            args, kw = object.__getattribute__(o, "_args_")
            cls.__init__(o, *args, **kw)
    return d
