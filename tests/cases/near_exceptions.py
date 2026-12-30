# Exceptions caught where they are raised, and __getattr__ that fails under getattr() with a default: the short ways must not be seen
import sys
import traceback

D = {"a": 1}
class Sub(dict):
    def __missing__(self, k): return "missing " + str(k)
class Odd:
    def __hash__(self): raise KeyError("from hash")
class Keys:
    def __getitem__(self, k): raise KeyError("own", k)
def lines(e): return [(t.tb_lineno - t.tb_frame.f_code.co_firstlineno, t.tb_frame.f_code.co_name) for t in walk(e.__traceback__)]
def walk(t):
    while t: yield t; t = t.tb_next
def look(d, k):
    try:
        x = d[k]
    except KeyError as e: return "KeyError", e.args, lines(e), type(e.__context__).__name__, e.__suppress_context__
    except (TypeError, IndexError) as e: return type(e).__name__, str(e), lines(e)
    else: return "else", x
    finally: log.append(sys.exc_info()[0])
log = []
for d, k in ((D, "a"), (D, "b"), (D, []), (D, (1, 2)), (Sub(a=1), "z"), ([1], 3), ([1], "x"), (Keys(), 1), (D, Odd()), (None, 1), ("abc", 9), ({}, 1.5)): print(look(d, k))
print(log, sys.exc_info())


def several(k):
    out = []
    for i in range(3):
        try:
            try:
                v = D[k] + D[i]
            except ValueError: out.append("no")
            out.append(v)
        except KeyError as e:
            out.append(e.args[0])
            if i == 1: continue
        else: out.append("else")
        finally: out.append(i)
    return out
print(several("a"), several("q"))


def raising(n):
    try:
        if n == 0: raise ValueError("zero")
        if n == 1: raise KeyError
        if n == 2: raise 5
        if n == 3: raise OSError(2, "x") from ValueError("cause")
        for i in range(3):
            if i == 2: raise IndexError(i)
    except ValueError as e: return "value", str(e), lines(e)
    except KeyError as e: return "key", e.args, lines(e), sys.exc_info()[1] is e
    except TypeError as e: return "type", str(e), lines(e)
    except OSError as e: return "os", repr(e.__cause__), lines(e)
for n in range(4): print(raising(n))
try: raising(4)
except IndexError as e: print("out", e, lines(e))


def context():
    try:
        try: D["first"]
        except KeyError:
            try: raise ValueError("second")
            except ValueError as e: inner = e; raise TypeError("third")
    except TypeError as e: return [type(x).__name__ for x in chain(e)], [type(x).__name__ for x in chain(inner)], lines(e)
def chain(e):
    while e: yield e; e = e.__context__
print(context(), sys.exc_info())
def again():
    try:
        try: D["again"]
        except KeyError as e: raise
    except KeyError as e: return lines(e)
def same():
    try: D["x"]
    except KeyError as e: kept = e
    try: raise kept
    except KeyError as e: return lines(e), e is kept, e.__context__
print(again(), same())
def gen():
    for k in ("a", "nope", "a"):
        try: yield D[k]
        except KeyError as e: yield "gen " + str(e), lines(e)
print(list(gen()))
def in_with():
    class M:
        def __enter__(s): return s
        def __exit__(s, t, v, tb): seen.append((t.__name__, tb.tb_lineno - tb.tb_frame.f_code.co_firstlineno)); return True
    seen = []
    try:
        with M(): D["w"]
        with M(): raise ValueError
        seen.append("after"); D["end"]
    except KeyError as e: seen.append(str(e))
    return seen
print(in_with())
class Tmp:
    def __init__(s, n): s.n = n
    def __del__(s): order.append("del " + s.n)
    def __getitem__(s, i): raise KeyError
order = []
def temporaries():
    try: a = Tmp("a"); {}[len([Tmp("b")])]
    except KeyError: order.append("handler")
    order.append("end")
temporaries(); print(order)
try: D["module level"]
except KeyError as e: print(e, e.__traceback__.tb_next)
print([k for k in "ab" if (lambda q: (lambda: look(D, q))()[0])(k) == "else"])


# ---- __getattr__
calls = []
class A:
    def __getattr__(self, n):
        calls.append(n)
        if n == "value": return 1
        if n == "none": return None
        if n == "other": raise ValueError("other")
        if n == "sub": raise MyError(n)
        if n == "key": return D[n]
        try: return D[n]
        except KeyError: raise AttributeError(f"no {n}")
class MyError(AttributeError): pass
class Through:
    def __getattr__(self, n): return getattr(a, n)
class Dot:
    def __getattr__(self, n): return a.zork if n != "deep" else self.zork
class Fin:
    def __getattr__(self, n):
        try: raise AttributeError(n)
        finally: calls.append("finally")
class WithIt:
    def __getattr__(self, n):
        with Quiet(): raise AttributeError(n)
        return "after with"
class Quiet:
    def __enter__(s): pass
    def __exit__(s, *a): return True
class Locked:
    def __getattr__(self, n):
        calls.append("in")
        try: return getattr(a, n)
        finally: calls.append(type(sys.exc_info()[1]).__name__); seen.append(lines(sys.exc_info()[1]) if sys.exc_info()[1] else None)
class Kept:
    def __getattr__(self, n):
        e = AttributeError(n); seen.append(e); raise e
class NearCatch:
    def __getattr__(self, n):
        try: return getattr(a, n)
        except AttributeError as e: seen.append((str(e), e.name, e.obj is a, lines(e))); raise
class PropOnly:
    @property
    def p(self): raise AttributeError("only p")
seen = []
class Loops:
    def __getattr__(self, n):
        inner = [getattr(a, "nope", "d"), hasattr(a, "nope")]
        raise AttributeError(inner)
def wrap(f):
    def g(self, n):
        try: return f(self, n)
        except AttributeError as e: raise AttributeError("wrapped " + str(e))
    return g
class Wrapped:
    @wrap
    def __getattr__(self, n): raise AttributeError(n)
class Prop:
    @property
    def p(self): raise AttributeError("in property")
    def __getattr__(self, n): raise AttributeError("asked " + n)
class Gets:
    def __getattribute__(self, n):
        if n == "x": raise AttributeError("x")
        return object.__getattribute__(self, n)
class GetsAsk(Gets):
    def __getattr__(self, n): raise AttributeError("ask " + n)
a = A()
for o in (a, Through(), Dot(), Fin(), WithIt(), Loops(), Wrapped(), Prop(), Gets(), GetsAsk(), Locked(), Kept(), NearCatch(), PropOnly()):
    row = []
    for n in ("value", "none", "a", "nope", "other", "sub", "key", "p", "x", "deep"):
        for how in (lambda: getattr(o, n, "default"), lambda: hasattr(o, n), lambda: getattr(o, n)):
            try: row.append(how())
            except Exception as e: row.append((type(e).__name__, str(e)[:60], [x[1] for x in lines(e)][1:]))
    print(type(o).__name__, row)
print(len(calls), sys.exc_info(), calls[-6:])
print([(str(e), e.name, lines(e), type(e.__context__).__name__) if isinstance(e, Exception) else e for e in seen])
def direct():
    f = A.__getattr__
    try: return f(a, "nope")
    except AttributeError as e: return str(e), lines(e), e.name, type(e.__context__).__name__
print(direct()); getattr(a, "nope", 0); print(direct())
def handling():
    try: D["outer"]
    except KeyError as e: getattr(a, "nope", 0); hasattr(Through(), "nope"); return sys.exc_info()[1] is e, e.__context__
print(handling())
try: a.nope
except AttributeError: traceback.print_exc(file=sys.stdout) if False else print("caught")
