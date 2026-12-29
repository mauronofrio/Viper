# Subclasses of aliases and of type, dir() of an alias, tracebacks made by hand, names that a decorator copies.
import contextvars, functools, sys, types


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:110])
    except BaseException as e: print(type(e).__name__, str(e)[:150])


a = list[int]
print(set(dir(list)) <= set(dir(a)), [n for n in ("__origin__", "__args__", "__parameters__", "__mro_entries__", "__typing_unpacked_tuple_args__", "__unpacked__") if n in dir(a)])
class Bad(types.GenericAlias):
    def __new__(cls, *args, **kwargs): return super().__new__(cls, *args, **kwargs)
t(Bad); t(Bad, list, int, bad=int)
class Sub(types.GenericAlias): pass
x = Sub(list, int); print(type(x).__name__, x.__origin__, x.__args__, x == list[int], isinstance(x, types.GenericAlias)); t(x, "ab")
class M(type): pass
t(lambda: M[int]); t(lambda: type[int]); t(lambda: int[int])
class S(type(a)): pass
v = contextvars.ContextVar[int]; print(v.__origin__, v.__args__, contextvars.Token[str])
def f(): pass
for w in (staticmethod(f), classmethod(f), functools.wraps(f)(lambda: 0)):
    for n in ("__name__", "__qualname__", "__module__", "__doc__"): print(getattr(w, n) is getattr(f, n), end=" ")
print()
def raiser():
    try: raise ValueError
    except ValueError as e: return e.__traceback__
tb = raiser(); T = types.TracebackType; fr = tb.tb_frame
n = T(tb, fr, 1, 7); print(type(n).__name__, n.tb_next is tb, n.tb_lineno, n.tb_lasti, T(None, fr, 5, 8).tb_next)
t(T, "no", fr, 1, 1); t(T, tb, "no", 1, 1); t(T, tb, fr, "x", 1); t(T, tb, fr, 1, "x"); t(T); t(T, tb, fr, 1)
k = T(tb_next=None, tb_frame=fr, tb_lasti=1, tb_lineno=2); print(k.tb_lineno)
def put(o, v): o.tb_next = v
t(put, tb, "x"); t(put, tb, tb); put(tb, k); print(tb.tb_next is k, tb.tb_next.tb_lineno); t(put, k, tb); put(tb, None); print(tb.tb_next)
try: raise KeyError("a").with_traceback(n)
except KeyError as e:
    q = e.__traceback__; c = 0
    while q: c += 1; q = q.tb_next
    print(c)
