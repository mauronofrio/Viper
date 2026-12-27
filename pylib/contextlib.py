import sys
from functools import wraps


class _GeneratorContextManager:
    def __init__(self, func, args, kwds):
        self.gen = func(*args, **kwds)

    def __enter__(self):
        try:
            return next(self.gen)
        except StopIteration:
            raise RuntimeError("generator didn't yield") from None

    def __exit__(self, typ, value, tb):
        if typ is None:
            try:
                next(self.gen)
            except StopIteration:
                return False
            raise RuntimeError("generator didn't stop")
        try:
            self.gen.throw(value)
        except StopIteration as e:
            return e is not value
        except BaseException as e:
            if e is not value:
                raise
            return False
        raise RuntimeError("generator didn't stop after throw()")


def contextmanager(func):
    @wraps(func)
    def helper(*args, **kwds):
        return _GeneratorContextManager(func, args, kwds)
    return helper


class suppress:
    def __init__(self, *exceptions):
        self._exceptions = exceptions

    def __enter__(self):
        return self

    def __exit__(self, typ, value, tb):
        return typ is not None and issubclass(typ, self._exceptions)


class closing:
    def __init__(self, thing):
        self.thing = thing

    def __enter__(self):
        return self.thing

    def __exit__(self, *exc):
        self.thing.close()


class nullcontext:
    def __init__(self, enter_result=None):
        self.enter_result = enter_result

    def __enter__(self):
        return self.enter_result

    def __exit__(self, *exc):
        pass


class AbstractContextManager:
    def __enter__(self): return self
    def __exit__(self, *a): return None


class ContextDecorator:
    def _recreate_cm(self): return self

    def __call__(self, func):
        @wraps(func)
        def inner(*args, **kwds):
            with self._recreate_cm():
                return func(*args, **kwds)
        return inner


class _Redirect:
    def __init__(self, new_target): self._new, self._old = new_target, []

    def __enter__(self):
        self._old.append(getattr(sys, self._stream))
        setattr(sys, self._stream, self._new)
        return self._new

    def __exit__(self, *a): setattr(sys, self._stream, self._old.pop())


class redirect_stdout(_Redirect): _stream = "stdout"
class redirect_stderr(_Redirect): _stream = "stderr"


class chdir:
    def __init__(self, path): self.path, self._old = path, []

    def __enter__(self):
        import os
        self._old.append(os.getcwd())
        os.chdir(self.path)

    def __exit__(self, *a):
        import os
        os.chdir(self._old.pop())


class ExitStack:
    def __init__(self): self._cbs = []
    def __enter__(self): return self

    def push(self, exit):
        self._cbs.append(exit.__exit__ if hasattr(exit, "__exit__") else exit)
        return exit

    def enter_context(self, cm):
        r = cm.__enter__()
        self._cbs.append(cm.__exit__)
        return r

    def callback(self, f, /, *a, **k):
        self._cbs.append(lambda *exc: f(*a, **k) and None)
        return f

    def pop_all(self):
        n = type(self)()
        n._cbs, self._cbs = self._cbs, []
        return n

    def close(self): self.__exit__(None, None, None)

    def __exit__(self, typ, exc, tb):
        cur, had = exc, exc is not None
        while self._cbs:
            cb = self._cbs.pop()
            try:
                if cb(None if cur is None else type(cur), cur, None):
                    cur = None
            except BaseException as e:
                cur = e
        if cur is not None and cur is not exc:
            raise cur
        return had and cur is None
