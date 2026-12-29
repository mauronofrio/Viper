# Names, frames and lines of generators; the hooks that show exceptions.
import io, sys, contextlib, warnings, types


def show(f, *a, **k):
    try: r = f(*a, **k)
    except BaseException as e: print(type(e).__name__, e)
    else: print(repr(r))


def gen():
    yield 1
    yield 2


async def co(): return 1
async def ag(): yield 1

for g in gen(), co(), ag():
    print(g.__name__, g.__qualname__)
    g.__name__ = "name"; g.__qualname__ = "a.qual"
    print(g.__name__, g.__qualname__, repr(g).split(" at ")[0])
    show(setattr, g, "__name__", 123); show(setattr, g, "__qualname__", 1); show(delattr, g, "__name__")
    show(setattr, g, "nothing", 1)
    if hasattr(g, "close"): g.close()

# gi_yieldfrom
def a():
    print(ga.gi_yieldfrom)
    yield
    print(ga.gi_yieldfrom)
def b(g):
    yield from g
    yield
ga = a(); gb = b(ga)
print(gb.gi_yieldfrom); gb.send(None)
print(gb.gi_yieldfrom is ga, gb.gi_yieldfrom.gi_code.co_name)
gb.send(None); print(gb.gi_yieldfrom); show(gb.send, None); print(gb.gi_yieldfrom)
def c(): yield from [1, 2]
g = c(); next(g); print(type(g.gi_yieldfrom).__name__)

# throw with three arguments
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    g = gen(); next(g); show(g.throw, TypeError, TypeError(24), None)
    g = gen(); next(g); show(g.throw, TypeError, 24)
    g = gen(); next(g); show(g.throw, TypeError(24))
print([(x.category.__name__, str(x.message)) for x in w])
g = gen(); next(g); show(g.throw, TypeError(1), 2); show(g.throw, 5); show(g.throw); show(g.throw, TypeError, 1, 5)

# the context of an exception thrown in
def f():
    try: raise KeyError("a")
    except Exception: yield
def h(): yield from f()
g = h(); g.send(None)
try: g.throw(ValueError)
except Exception as e: print(type(e.__context__), e.__context__.args)
def f2():
    try: raise KeyError("a")
    except Exception:
        try: yield
        except Exception as e: print(type(e.__context__), e.__context__ and e.__context__.args); yield "b"
g = f2(); g.send(None); print(g.throw(ValueError))
def f3():
    yield 1
    yield sys.exception()
g = f3()
try: raise KeyError("out")
except KeyError: print(next(g)); print(next(g))

# lines counted from that of the function
def lines(f):
    try: f()
    except Exception as e:
        t = e.__traceback__.tb_next; r = []
        while t: r.append((t.tb_lineno - t.tb_frame.f_code.co_firstlineno, t.tb_frame.f_code.co_name)); t = t.tb_next
        print(r)
def simple():
    1 / 0
    pass
def after():
    try: 1 / 0
    except ZeroDivisionError:
        raise
def named():
    try:
        1 / 0
    except Exception as exc:
        1 / 0
        pass
def final():
    try: pass
    finally:
        1 / 0
def nested(): simple()
@(lambda f: f)
def decorated():
    1 / 0
for f in simple, after, named, final, nested, decorated: lines(f)
print(simple.__code__.co_firstlineno, decorated.__code__.co_firstlineno, gen().gi_code.co_firstlineno)

# hooks
def hook(f, *a):
    old = sys.stderr; sys.stderr = s = io.StringIO()
    try: f(*a)
    finally: sys.stderr = old
    print(s.getvalue())
class E1(Exception): pass
class E2(Exception):
    def __str__(self): return "with text"
class E3(Exception):
    def __str__(self): raise ValueError
E3.__module__ = "other"
for e in E1("one"), E2(), E3(), KeyError("k"), ValueError(), SyntaxError("bad", ("bad.py", 1, 2, "abcdefg", 1, 7)), SyntaxError("bad", ("bad.py", 1, 1, "abcdefg", 1, 100)), SyntaxError("bad"), OSError(2, "none", "x"):
    hook(sys.excepthook, type(e), e, None)
    hook(sys.__excepthook__, type(e), e, None)
try: raise ValueError("a") from KeyError("b")
except ValueError as e: e.__traceback__ = None; hook(sys.excepthook, type(e), e, None)
show(sys.excepthook); show(sys.excepthook, 1)
hook(sys.excepthook, 1, 2, 3)

seen = []
old, sys.unraisablehook = sys.unraisablehook, lambda u: seen.append((u.exc_type, str(u.exc_value), u.err_msg, u.object))
class Del:
    def __del__(self): raise ValueError("del is broken")
class Bad:
    def __del__(self): raise E3
d = Del(); del d
print([(t, m, x, getattr(o, "__qualname__", o)) for t, m, x, o in seen]); seen.clear()
def ig():
    try: yield
    finally: raise RuntimeError("closing")
g = ig(); next(g); del g
print([(t, m, x, getattr(o, "__name__", o)) for t, m, x, o in seen]); seen.clear()
sys.unraisablehook = old
def drop():
    d = Del(); del d
old_err = sys.stderr; sys.stderr = s = io.StringIO()
drop(); sys.stderr = old_err
print([x.split(" at 0x")[0] for x in s.getvalue().splitlines() if not x.startswith("  File") and not x.startswith("    ")])

# groups with a wrong split()
class G(ExceptionGroup):
    def split(self, *a): return self.how
for how in None, "", (), (1,), 5, [1, 2], (None, None):
    try:
        try: g = G("g", [TypeError(1)]); g.how = how; raise g
        except* TypeError as e: print("caught", e)
        except* ValueError as e: print("value", e)
    except BaseException as e: print(type(e).__name__, e)
