# What the functions and types of builtins do at their edges.
import builtins, io, sys, types, warnings
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except BaseException as e: print(label, type(e).__name__, e)
    else: print(label, repr(r).partition(" object at ")[0])

print(None.__ne__(None), None.__ne__(0), None.__eq__(0), None.__eq__(None), NotImplemented.__ne__(1), Ellipsis.__eq__(Ellipsis))
class Z(int):
    def __hash__(self): return self
class X:
    def __hash__(self): return 2 ** 100
class T:
    def __hash__(self): return True
class F:
    def __hash__(self): return 1.5
print(hash(Z(42)), hash(X()) == hash(2 ** 100), hash(T()), {Z(3): 1}[3]); show("hash", hash, F())
for t in (type(None), type(Ellipsis), type(NotImplemented)):
    print(t() is t(), t()); show(t.__name__, t, 1); show(t.__name__, t, a=1)
print(type(None)() is None, type(...)() is ..., type(NotImplemented)() is NotImplemented)
sep = bytearray(b",")
def spoil():
    sep.clear()
    yield b"A"
    yield b"B"
show("join", sep.join, spoil()); print(sep)
show("dir", dir, 1, 2); show("vars", vars, 1, 2); show("vars", vars, 42)
class D:
    def __dir__(self): return 7
class E:
    def __dir__(self): return ("b", "a")
show("dir", dir, D()); show("dir", dir, E())
for f in (max, min):
    show("many", f, 1, 2, default=None); show("none", f); show("key", f, key=int); show("wrong", f, 1, 2, keystone=int); show("two", f, 1, 2, key=int, abc=int); show("call", f, 1, 2, key=1); show("empty", f, ()); show("ok", f, (), default=None, key=len); show("ok", f, 1, 2, key=None)
print(pow(2, 5, mod=7), pow(base=2, exp=5), pow(2, exp=3), pow(exp=2, base=3, mod=5), round(number=2.567, ndigits=1), round(2.5, ndigits=None), round(number=7), sum([1], start=4), sorted([2, 1], reverse=True))
for f, a, k in ((pow, (), {}), (pow, (1,), {}), (pow, (1,), {"mod": 3}), (pow, (1, 2, 3, 4), {}), (pow, (1, 2), {"x": 1}), (round, (), {}), (round, (1, 2, 3), {}), (round, (1,), {"x": 1}), (__import__, (), {}), (__import__, (1, 2, 3, 4), {}), (__import__, ("",), {}), (__import__, ("sys",), {"name": "sys"}), (__import__, ("nothing_here",), {}), (__import__, ("string\0",), {}), (input, (1, 2), {}), (len, (), {}), (sum, (), {}), (sorted, (), {}), (divmod, (1,), {}), (isinstance, (1,), {}), (setattr, (1,), {}), (getattr, (1,), {}), (getattr, (1, 2), {}), (iter, (), {}), (next, (), {}), (print, (1,), {"x": 2}), (print, (1,), {"sep": 2}), (print, (1,), {"end": 2}), (enumerate, (), {}), (zip, (1,), {}), (map, (1,), {}), (filter, (1,), {}), (reversed, (), {}), (reversed, ({1},), {}), (slice, (), {}), (range, (), {}), (super, (1,), {}), (property, (1, 2, 3, 4, 5), {}), (staticmethod, (), {}), (callable, (), {}), (id, (), {}), (chr, ("a",), {}), (ord, ("ab",), {}), (ord, (b"ab",), {}), (ord, (1,), {}), (memoryview, ("a",), {}), (complex, (1, 2, 3), {}), (bool, (1, 2), {}), (bool, (), {"x": 1})):
    show(f"{f.__name__} {a} {k}", f, *a, **k)
print(__import__(name="sys") is sys, __import__(name="time", level=0).__name__, __import__("os.path").__name__, __import__("os.path", fromlist=["join"]).join("a", "b")[0])
for v in (sys.maxsize + 1, -sys.maxsize - 10, None, 4.5, -10, True):
    show(f"len {v}", len, type("L", (), {"__len__": lambda self: v})())
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    print(bool(NotImplemented), not NotImplemented, 1 if NotImplemented else 2, NotImplemented and 3)
    print([(x.category.__name__, str(x.message)) for x in w])
keep = sys.stdin, sys.stdout
class Sink:
    def write(self, s): pass
    def flush(self): pass
def read(text, *a, out=None):
    sys.stdin = text if text is None or hasattr(text, "read") else io.StringIO(text); sys.stdout = Sink() if out is None else out
    try: r = input(*a)
    except Exception as e: r = type(e).__name__, str(e)
    finally: sys.stdin, sys.stdout = keep
    print(repr(r))
read("one\ntwo\n"); read("no end", "prompt"); read(""); read("a\r\n"); read(None); shut = io.StringIO("x"); shut.close(); read(shut); buf = io.StringIO(); read("abc\n", "say: ", out=buf); print(repr(buf.getvalue()))
del sys.stdout
try: input("x")
except RuntimeError as e: err = e
finally: sys.stdout = keep[1]
print(err)
show("format", format, object(), "s"); show("format", format, None, "5"); show("format", format, 1, 5); show("format", format, [], "")
class St(str): pass
print(repr(format(0, St("10"))))
# --- type() with three arguments
for a, k in (((), {}), (("A", ()), {}), (("A", (), {}, ()), {}), (("A", ()), {"dict": {}}), (("A", [], {}), {}), (("A", (), types.MappingProxyType({})), {}), (("A", (None,), {}), {}), (("A", (bool,), {}), {}), (("A", (int, str), {}), {}), ((b"A", (), {}), {}), (("A\0B", (), {}), {}), (("A\udcdcB", (), {}), {}), (("A", (), {"__qualname__": b"B"}), {}), (("A", (), {"__doc__": "x\udcdcy"}), {}),
             (("A", (), {"__slots__": b"x"}), {}), (("A", (int,), {"__slots__": "x"}), {}), (("A", (), {"__slots__": ""}), {}), (("A", (), {"__slots__": "42"}), {}), (("A", (), {"__slots__": "x\0y"}), {}), (("A", (), {"__slots__": "x", "x": 0}), {}), (("A", (), {"__slots__": ("__dict__", "__dict__")}), {}), (("A", (), {"__slots__": ("__weakref__", "__weakref__")}), {}), (("A", (X,), {"__slots__": "__dict__"}), {}), (("A", (X,), {"__slots__": "__weakref__"}), {}), (("A", (X, X), {}), {})):
    show(f"type {a!a}", type, *a, **k)
A = type("A.b", (), {"__qualname__": "B.C", "x": 1}); print(A.__name__, A.__qualname__, A.__module__, "__qualname__" in vars(A), A)
for n in ("Q", "é", "", "A\0B", "A\udcdcB", b"A", 5):
    def put(): A.__name__ = n
    show(f"name {n!a}", put); print(ascii(A.__name__), A.__qualname__)
for n in ("D.E", b"B", None):
    def put(): A.__qualname__ = n
    show(f"qualname {n!a}", put); print(A.__qualname__)
def gone(n):
    def f(): delattr(A, n)
    return f
for n in ("__name__", "__qualname__", "__module__", "__type_params__", "__bases__", "__dict__", "__mro__", "nothing"): show(f"del {n}", gone(n))
class G[P]: pass
G.__type_params__ = "whatever"; print(G.__type_params__)
for doc in ("x", "é", "x\0y", b"x", 42, None):
    A = type("A", (), {"__doc__": doc}); print(ascii(A.__doc__), end=" ")
    A.__doc__ = 5; print(A.__doc__, end=" ")
print(__debug__, type(__builtins__).__name__, callable(__builtins__.len), __builtins__ is builtins)
class P: pass
class Q(P): pass
show("order", type, "X", (P, Q), {}); show("order", type, "X", (object, P), {})
