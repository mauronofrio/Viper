# Errors of properties and __getattr__, cells emptied by hand, __class__ in odd places, attributes of functions in dir().
import types


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:110])
    except BaseException as e: print(type(e).__name__, str(e)[:150])


def booh(self): raise AttributeError("booh")
class A: a = property(booh)
t(lambda: A().a); t(hasattr, A(), "a"); t(getattr, A(), "a", 5)
class I: __init__ = property(booh)
t(I)
class G:
    a = property(booh)
    def __getattr__(self, n): return "asked " + n
t(lambda: G().a)
class R: pass
R.__call__ = R()
try: R()()
except RecursionError as e: print("RecursionError")
def cell():
    a = 12
    def f(): return a
    c = f.__closure__[0]; c.cell_contents = 9; print(a, f(), c.cell_contents)
    del c.cell_contents; t(lambda: c.cell_contents); t(f)
    try: print(a)
    except UnboundLocalError as e: print(type(e).__name__, e)
    except NameError as e: print(type(e).__name__, e)
    a = 3; print(f(), a)
cell()
def loop():
    n = 0
    def f():
        nonlocal n
        n += 1
        return n
    f(); c = f.__closure__[0]; del c.cell_contents
    t(f)
    try: n += 1
    except UnboundLocalError as e: print(type(e).__name__, e)
    n = 5; print(f(), n)
loop()
class X:
    def f(self): return super().__repr__()[:9]
    __class__ = 413
print(X().f(), X().__class__)
def g(): pass
g.known_attr = 7; print("known_attr" in dir(g), g.__dict__, set(dir(g)) - set(dir(t)))
class M:
    def m(self): pass
M.m.tag = 1; print("tag" in dir(M().m), M().m.tag, "tag" in dir(M.m)); t(setattr, M().m, "tag", 2); t(setattr, M().m, "__class__", int)
print(g.__builtins__ is t.__builtins__, "len" in g.__builtins__); t(setattr, g, "__builtins__", {}); t(setattr, g, "__globals__", {}); t(setattr, g, "__closure__", ())
