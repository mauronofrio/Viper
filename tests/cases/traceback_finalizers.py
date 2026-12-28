# code that runs while an exception goes through is not part of its traceback
import traceback, weakref


class Lock:
    def __enter__(self): return self
    def __exit__(self, *a): self.done()
    def done(self): pass


class D:
    def __del__(self):
        with Lock(): helper()


def helper(): return [x for x in range(2)]
def gone(ref): helper()


class T: pass


def fails():
    d = D(); t = T(); r = weakref.ref(t, gone); keep.append(r)
    raise ValueError("x")


def outer():
    d = D()
    try:
        fails()
    finally:
        helper()


keep = []
try:
    outer()
except ValueError as e:
    print([f.name for f in traceback.extract_tb(e.__traceback__)])
