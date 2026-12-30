import inspect, sys
def t(n, f):
    try: print(n, f())
    except BaseException as e: print(n, type(e).__name__, str(e)[:170])
class A: pass
class B(A): pass
class S: __slots__ = ("a",)
class SD(S): pass
class W: __slots__ = ("__weakref__",)
class I(int): pass
class E(Exception): pass
class D(dict): x = 1
for c in (A, B, S, SD, W, I, E, D): print(c.__name__, sorted(k for k in c.__dict__ if k in ("__dict__", "__weakref__", "__slots__")), c.__dict__.get("__weakref__") is not None)
print(type(A.__dict__["__weakref__"]).__name__, type(A.__dict__["__dict__"]).__name__, A.__dict__["__dict__"], sorted(vars(A)))
a = A(); a.q = 1; print(A.__dict__["__dict__"].__get__(a), A.__dict__["__weakref__"].__get__(a), {k: v for k, v in A.__dict__.items() if not k.startswith("__")}, [k for k in dir(A) if k in ("__dict__", "__weakref__")])
def deco(c): return type(c)(c.__name__, c.__bases__, {k: v for k, v in c.__dict__.items() if k not in ("__dict__", "__weakref__")})
print(deco(A)().__dict__)
def slotted(c, names):
    d = {k: v for k, v in c.__dict__.items() if k not in ("__dict__", "__weakref__")}; d["__slots__"] = names; return type(c)(c.__name__, c.__bases__, d)
t("two", lambda: slotted(B, ("x", "__weakref__"))); t("ok", lambda: slotted(A, ("x", "__weakref__")).__slots__)

print(type(__builtins__).__name__, __builtins__ is sys.modules["builtins"])
for f in (len, print, sorted, [].append, {}.get, dict.get, str.join, "".join, int.from_bytes, dict.fromkeys, object, dict.__init__, dict.__getitem__, int.__add__, (5).__add__, isinstance, open, min, dict, int, str, type, range, zip, Exception, list, sum, "".split, [].sort, sys.exit, abs, getattr, divmod, max, float, complex, bytes, map, super, property, classmethod, staticmethod, enumerate, slice, memoryview, hash, id, iter, next, input, vars, dir):
    t(getattr(f, "__qualname__", "?"), lambda: inspect.signature(f))

