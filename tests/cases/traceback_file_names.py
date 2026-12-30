import traceback
_c = None
def f(func):
    global _c
    x = 1

    _c = _c or traceback.extract_stack(limit=2)[-1]
    syn = (_c[0], _c[1] + 8)

    def wrapper(*args):
        while 1:
            try:
                a = 1
                return func(*args)
            except TypeError as te:
                fr = traceback.extract_tb(te.__traceback__, limit=2)
                print([(x[1], x[2]) for x in fr], _c[1], fr[-1][:2] == syn, fr[-1][0] == _c[0]); return
    return wrapper
f(lambda: 1)(1, 2, 3); f(lambda s: (lambda: 1)(1))(5); f(int)("x", 5, 6)
def deep(): f(lambda: 1)(1)
try: deep()
except Exception: pass
class E1(Exception): __slots__ = ("a", "__weakref__")
class E2(Exception): __slots__ = ("__weakref__",)
import weakref; e = E2(); print(weakref.ref(e)() is e, E2.__dict__.get("__weakref__") is not None)
for b, s in ((E2, ("__weakref__",)), (Exception, ("__dict__",)), (object, ("__dict__", "__weakref__")), (type("A", (), {}), ("__weakref__",)), (type("A", (), {}), ("__dict__",)), (E1, ("b",))):
    try: print(sorted(k for k in type("X", (b,), {"__slots__": s}).__dict__ if k in s))
    except TypeError as x: print(x)
