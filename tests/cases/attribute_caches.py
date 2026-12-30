# Attributes asked again and again at the same place, while the object, its __dict__ or its class change
from functools import cached_property


def read(o): return o.x
def write(o, v): o.x = v
def both(o, times=3):
    out = []
    for _ in range(times):
        try: out.append(read(o))
        except AttributeError as e: out.append(str(e))
    return out


class Plain:
    def __init__(self): self.a, self.x, self.b = 1, 2, 3


p = Plain(); print(both(p)); d = p.__dict__
print(both(p)); d["x"] = 5; print(both(p)); write(p, 6); write(p, 7); print(d, both(p))
del d["a"]; print(both(p)); del d["x"]; print(both(p)); d["x"] = 8; print(both(p), d)
for i in range(40): d[f"k{i}"] = i
print(both(p)); d["".join(["", "x"])] = 9; print(both(p)); del p.x; print(both(p)); write(p, 10); write(p, 11); print(both(p), list(d)[-1])
p.__dict__ = {"x": "new", "z": 1}; print(both(p), d["x"]); write(p, "w"); print(p.__dict__, d["x"]); p.__dict__ = {}; print(both(p)); write(p, 1); print(vars(p))
d = p.__dict__; d.clear(); print(both(p)); d.update(x=3); print(both(p)); d.pop("x"); print(both(p)); d.setdefault("x", 4); print(both(p))
class D(dict): pass
p.__dict__ = D(x=1); print(both(p)); write(p, 2); print(both(p), dict(p.__dict__))
q = Plain(); q.__dict__; r = Plain(); r.__dict__
for o in (q, r, Plain(), q, Plain(), r): write(o, read(o) + 1); print(read(o), end=" ")
print()


class Marker: pass                      # not a descriptor
class Get:
    def __get__(self, o, c=None): return "got"
class GetSet(Get):
    def __set__(self, o, v): print("set", v)
class OnlySet:
    def __set__(self, o, v): o.__dict__["x"] = ("stored", v)
class OnlyDelete:
    def __delete__(self, o): print("deleted")


for kind in (Marker, Get, GetSet, OnlySet, OnlyDelete):
    class C: x = kind()
    c = C(); first = [v if isinstance(v, str) else type(v).__name__ for v in both(c)]; second = []
    for v in (1, 2):
        try: write(c, v)
        except AttributeError as e: second.append(f"{type(e).__name__} {e}")
        second.append(both(c, 2) if not isinstance(read(c), kind) else kind.__name__)
    c.__dict__["x"] = "direct"; third = read(c); third = third if isinstance(third, (str, tuple)) else type(third).__name__
    print(kind.__name__, first, second, third, sorted(c.__dict__))

# a class that becomes a descriptor, and stops being one
class T: pass
class U: x = T()
u = U(); write(u, 1); write(u, 2); print(both(u)); u.__dict__; print(both(u))
T.__set__ = lambda s, o, v: print("now set", v); T.__get__ = lambda s, o, c=None: "from class"; print(both(u)); write(u, 3); print(vars(u))
del T.__set__; print(both(u)); write(u, 4); write(u, 5); print(both(u)); U.x = property(lambda s: "property"); print(both(u)); del U.x; print(both(u)); del u.x; print(both(u))


class Lazy:
    calls = 0
    @cached_property
    def x(self): Lazy.calls += 1; return [Lazy.calls]
l = Lazy(); print(both(l), l.x is l.x, Lazy.calls); del l.x; print(both(l)); write(l, 0); write(l, 1); print(both(l), Lazy.calls); m = Lazy(); print(both(m), both(l))


class S:
    __slots__ = "x", "__dict__"
s = S(); print(both(s)); write(s, 1); write(s, 2); s.y = 3; print(both(s), s.__dict__); s.__dict__["x"] = "hidden"; print(both(s)); del s.x; print(both(s)); write(s, 4); print(both(s), s.__dict__)
class W(Plain):
    def __getattr__(self, n): return "missing " + n
w = W(); w.__dict__; print(both(w)); del w.x; print(both(w)); write(w, 1); print(both(w))
class F(Plain):
    def __setattr__(self, n, v): super().__setattr__(n, ("F", v))
f = F(); f.__dict__; write(f, 1); write(f, 2); print(both(f))
class N(Plain): x = 5
n = N(); n.__dict__; print(both(n)); del n.x; print(both(n)); N.x = 6; print(both(n)); write(n, 7); print(both(n)); n.__class__ = Plain; print(both(n))
