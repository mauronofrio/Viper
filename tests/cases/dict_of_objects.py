"""x.__dict__[k] and the other uses of __dict__ that ask for no dict of their own: they must not be told from those of a real one."""
import types


def t(f, *a):
    try: r = f(*a)
    except Exception as e: r = (type(e).__name__, e.args)
    print(r)


class A:
    cls_attr = 1
    def __init__(self): self.x = 1; self.y = [2]
class Slots:
    __slots__ = ("a", "b")
class Mixed(Slots):
    pass
class Prop:
    fake = {"p": 1}
    @property
    def __dict__(self): return self.fake
class Get:
    def __getattribute__(self, n): return {"zz": 9} if n == "__dict__" else object.__getattribute__(self, n)
class Set:
    def __setattr__(self, n, v): print("set", n); object.__setattr__(self, n, v)
class D(dict): pass
class E(Exception): pass
def func(): pass


def item(o, k): return o.__dict__[k]
def caught(o, k):
    try: return o.__dict__[k]
    except KeyError as e: return "none", e.args
def put(o, k, v): o.__dict__[k] = v; return o.__dict__[k]
def has(o, k): return k in o.__dict__, k not in o.__dict__
def get(o, k): return o.__dict__.get(k), o.__dict__.get(k, "d")
def pop(o, k): return o.__dict__.pop(k, "d"), o.__dict__.pop(k, None)
def pop1(o, k): return o.__dict__.pop(k)
def rem(o, k): del o.__dict__[k]
def upd(o, d): o.__dict__.update(d); return sorted(map(str, o.__dict__))
def clear(o): o.__dict__.clear(); return o.__dict__
def same(o, p):
    if type(o) is types.SimpleNamespace: return
    o.__dict__ = p.__dict__.copy(); return o.__dict__ == p.__dict__, o.__dict__ is p.__dict__


def every(make):
    print("--", make.__name__)
    for k in ("x", "a", "nope", "cls_attr", "__class__", 5, None, [1]):
        for f in (item, caught, has, get): t(f, make(), k)
        t(put, make(), k, 7); t(pop, make(), k); t(pop1, make(), k); t(rem, make(), k)
    o = make(); t(put, o, "x", "new"); t(lambda: o.x); t(put, o, "n", 3); t(lambda: (o.n, list(o.__dict__)[-1])); t(pop, o, "x"); t(lambda: o.x)
    t(upd, make(), {"x": 5, "q": 6}); t(upd, make(), {1: 2, "x": 3}); t(upd, make(), [("k", 1)]); t(upd, make(), 5); t(upd, make(), {"__class__": 1})
    t(clear, make()); t(same, make(), A()); t(same, A(), make()); t(lambda: o.__dict__.get()); t(lambda: o.__dict__.pop(*[]))


def slots(): return Slots()
def mixed(): m = Mixed(); m.a = 1; m.x = 2; return m
def sub(): d = D(); d.x = 1; d["y"] = 2; return d
def exc(): e = E("m"); e.x = 1; return e
def fun(): f = types.FunctionType(func.__code__, globals()); f.x = 1; return f
def ns(): return types.SimpleNamespace(x=1)
def mod(): m = types.ModuleType("m"); m.x = 1; return m
def nothing(): return None
def aliased(): a = A(); a.keep = a.__dict__; return a
for m in (A, slots, mixed, Prop, Get, Set, sub, exc, ns, nothing): every(m)
for m in (fun, mod): t(item, m(), "x"); t(caught, m(), "zz"); t(put, m(), "k", 2); t(has, m(), "x"); t(get, m(), "x"); t(pop, m(), "x"); t(upd, m(), {})  if m is fun else None
t(item, A, "cls_attr"); t(put, A, "k", 1); t(has, A, "cls_attr"); t(get, A, "zz"); t(pop, A, "cls_attr")

a = A(); d = a.__dict__; a.__dict__["z"] = 1; print(d, a.z, "z" in d); d["w"] = 2; print(a.__dict__["w"], a.w, a.__dict__ is d); a.__dict__.pop("z"); print(d, hasattr(a, "z"))
b = A(); b.__dict__ = a.__dict__.copy(); b.w = 5; print(a.w, b.w, b.y is a.y, d["w"], vars(b)); c = A(); c.__dict__ = b.__dict__.copy(); c.new = 1; print(vars(b), vars(c)); print(hasattr(c, "new"), hasattr(b, "new"), hasattr(c, "__dict__"), hasattr(Slots(), "__dict__"), hasattr(5, "__dict__"))
a = A()
for i in range(200): a.__dict__[f"n{i}"] = i
print(len(a.__dict__), a.n150, a.__dict__["n199"], a.__dict__.pop("n0"), "n0" in a.__dict__, list(a.__dict__)[:4])
class Empty: pass
e = Empty(); e.__class__ = A; e.__dict__ = A().__dict__.copy(); print(type(e).__name__, e.x, e.y, e.cls_attr); s = Set(); s.__dict__ = A().__dict__.copy(); print(vars(s)); s.__dict__["q"] = 1; print(s.q)


class cached:                          # what most libraries have, in one form or another
    def __init__(self, f): self.f = f; self.name = f.__name__
    def __get__(self, o, cls=None):
        if o is None: return self
        r = o.__dict__[self.name] = self.f(o); return r
class C:
    def __init__(self): self.n = 0
    @cached
    def v(self): self.n += 1; return [self.n]
c = C(); print(c.v, c.v, c.v is c.v, c.n, vars(c)); del c.v; print(c.v, c.n); c.v = 5; print(c.v, C.v.name); print(c.__dict__.pop("v"), c.v)
class Weird(str): pass
c.__dict__[Weird("ww")] = 1; print(c.ww, [type(k).__name__ for k in c.__dict__])
