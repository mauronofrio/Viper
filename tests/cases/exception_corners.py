import sys
import weakref


def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except BaseException as e: print(type(e).__name__, e)


# the Unicode errors keep what they are given and check it
show(UnicodeDecodeError, "ascii", bytearray(b"\xff"), 0, 1, "ordinal not in range")
show(UnicodeEncodeError, "ascii", b"x", 0, 1, "r")
show(UnicodeEncodeError, "ascii", "x", 0, 1)
show(UnicodeEncodeError)
u = UnicodeEncodeError("baz", "xxxxx", 1, 5, "foo")
print(u)
u.end = 2
print(u)
u.end, u.reason, u.encoding = 5, 965230951443685724997, 4000
show(str, u)
u = UnicodeDecodeError("baz", b"xxxxx", 1, 5, "foo")
u.end = 2
print(u, u.args)
u = UnicodeTranslateError("xxxx", 1, 5, "foo")
print(u)
u.end = 2
print(u)
for c in UnicodeEncodeError, UnicodeDecodeError, UnicodeTranslateError:
    e = c.__new__(c)
    print(repr(str(e)))
for obj in ("", "abc", "\xe9", "\u20ac", "\U0001f600"):
    for s, t in ((-5, 1), (0, 0), (0, 1), (2, 1), (10, 20), (0, 100)):
        try: print(ascii(str(UnicodeEncodeError("utf-8", obj, s, t, ""))), ascii(str(UnicodeTranslateError(obj, s, t, ""))), str(UnicodeDecodeError("utf-8", obj.encode(), s, t, "")))
        except Exception as e: print(type(e), e)

# attributes that have to be exceptions, tracebacks or tuples
e = IndexError(4)
for n, v in (("__traceback__", 5), ("__cause__", 5), ("__context__", 5), ("__suppress_context__", "x"), ("args", 5), ("args", "ab")):
    show(setattr, e, n, v)
for n in "__traceback__", "__cause__", "__context__", "args", "__suppress_context__":
    show(delattr, e, n)
show(e.with_traceback, 5)
show(e.with_traceback, None)
print(e.args, e.__suppress_context__)
e.__cause__ = KeyError()
print(e.__suppress_context__)

# ImportError, AttributeError, NameError, SystemExit, StopIteration
show(ImportError, invalid="k")
show(ImportError, "test", invalid="k")
show(ImportError, "test", invalid="k", another=True)
i = ImportError("test", name="n", path="p")
print(i, i.name, i.path, i.msg)
i.__init__()
print(i, i.name, i.path, i.msg, i.args)
i.name = 5
del i.name
print(i.name)
show(NameError, "x", name="n", foo=1)
show(AttributeError, "x", name="n", obj=1, z=2)
a = AttributeError("x", name="n", obj=1)
a.__init__("y")
print(a.name, a.obj, a.args)
for args in ((), (1,), (1, 2)):
    print(SystemExit(*args).code, StopIteration(*args).value)
show(KeyError, 1, a=2)
show(ValueError, a=2)

# OSError
for args in ((), (1,), (2, "x"), (2, "x", "f"), (2, "x", "f", None, "g"), (2, "x", "f", 5, "g"), (13, "x"), (1, 2, 3, 4, 5, 6)):
    o = OSError(*args)
    print(repr(o), str(o), o.args, o.errno, o.strerror, o.filename, o.filename2)
class MyOS(OSError):
    def __init__(self, bar): self.bar = bar; super().__init__(1, "m" + bar)
print(repr(MyOS("z")), MyOS("z").errno)
class MyOS2(OSError):
    def __new__(cls, a, b): return super().__new__(cls, a + b)
print(repr(MyOS2("a", "b")), MyOS2("a", "b").errno)


# contexts do not make rings; what an except clause leaves behind
class A(Exception): pass
class B(Exception): pass
class C(Exception): pass
try:
    try: raise A
    except A as a_:
        x = a_
        try: raise B
        except B as b_:
            y = b_
            raise x
except A as e:
    print(repr(e.__context__), y.__context__)
def f():
    try:
        try: raise KeyError("a")
        finally: raise ValueError("b")
    except ValueError as e: return e
print(repr(f().__context__), sys.exc_info())
class Obj: pass
o = Obj()
r = weakref.ref(o)
def g(o):
    try: raise ValueError(o)
    except ValueError as e: e.x = o
g(o)
del o
print(r())
def g(o):
    for _ in 1, 2:
        try: raise A(o)
        except A: pass
        finally: o = None
    return r()
o = Obj(); r = weakref.ref(o)
class Ctx:
    def __enter__(self): return self
    def __exit__(self, t, v, tb): return True
with Ctx(): raise ValueError(o)
del o
print(r())


# subclasses that are not made or not checked as usual
class Bad(Exception):
    def __new__(cls, *a): return []
def bad():
    raise Bad
show(bad)
class NoStr(Exception):
    def __str__(self): return 5
show(str, NoStr())
print(repr(NoStr(1)))
show(lambda: exec("raise 5"))
def rf(): raise ValueError from 5
show(rf)
def rn(): raise ValueError from None
show(rn)
def rt(): raise KeyError from KeyError
try: rt()
except KeyError as e: print(repr(e.__cause__), e.__suppress_context__)
def ex():
    try: raise ValueError
    except 5: pass
show(ex)
def ex():
    try: raise ValueError
    except (KeyError, "x"): pass
show(ex)
print(SyntaxError("m", ("f", 1, 2, "t")).text, SyntaxError("m", ("f", 1, 2, "t", 3, 4)).end_offset, SyntaxError("m", ("f", 1, 2, "t")), SyntaxError("m").lineno)
show(SyntaxError, "m", 5)
show(SyntaxError, "m", (1,))
