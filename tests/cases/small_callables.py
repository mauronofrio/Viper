# partial, the getters of operator and copy.copy, whose usual cases have short ways of their own
import copy
import copyreg
import operator
import pickle
from functools import partial, partialmethod
from operator import attrgetter, itemgetter, methodcaller


def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = type(e).__name__, str(e)
    print(r)
def f(*a, **k): return a, k
p = partial(f, 1, 2, x=3, y=4)
for a, k in (((), {}), ((5,), {}), ((), {"x": 9}), ((6,), {"z": 0, "y": 1})): show(p, *a, **k)
print(p.func is f, p.args, p.keywords); p.keywords["n"] = 1; show(p); p.tag = "t"; q = partial(p, 7, x=0); print(q.func is p, q.args, q.keywords); show(q); r = partial(partial(f, 1), 2, w=1); print(r.func is f, r.args, r.keywords); show(r)
show(partial); show(partial, 5); show(partial(len), [1, 2]); show(partial(int, base=2), "101"); show(partial(int, base=2), "101", base=10); show(partial(len)); show(partial(f, func=1, self=2), args=3)
class P(partial):
    def __call__(self, *a): return "P", super().__call__(*a)
    def extra(self): return self.args
s = P(f, 1); show(s, 2); print(s.extra(), type(partial(s, 3)).__name__, isinstance(s, partial)); show(partial(s, 3), 4)
class M:
    def m(self, *a, **k): return type(self).__name__, a, k
    pm = partialmethod(m, 1, k=2)
    held = partial(f, "held")
show(M().pm, 5); show(M.held, 1); u = pickle.loads(pickle.dumps(partial(f, 1, b=2))); show(u, 3); c = copy.copy(p); print(c.args, c.keywords, c.tag, c.func is f); c = copy.deepcopy(p); print(c.args, c.keywords, c.keywords is p.keywords)
p.__setstate__((f, (8,), {"s": 1}, None)); show(p); show(p.__setstate__, 5); print(repr(partial(f, 1, z=2)).replace(repr(f), "F")); show(setattr, p, "func", 1)


class O: pass
o = O(); o.a = o; o.b = 5; o.c = {"k": [1, 2]}
for g in (attrgetter("b"), attrgetter("a.a.b"), attrgetter("b", "a.b"), itemgetter("b"), attrgetter("zz"), attrgetter("a.zz.b"), attrgetter("")): show(g, o); print(g)
for g, v in ((itemgetter(1), "abc"), (itemgetter(1, 0), [5, 6]), (itemgetter("k"), o.c), (itemgetter(slice(1, 3)), "abcd"), (itemgetter(9), [1]), (itemgetter("q"), {}), (itemgetter(0), 5)): show(g, v)
for g in (attrgetter("b"), itemgetter(0), methodcaller("m")): show(g); show(g, 1, 2); show(g, o=1)
show(attrgetter, 5); show(methodcaller("m", 1, z=2), M()); show(methodcaller("upper"), "x"); show(methodcaller("nope"), "x"); show(methodcaller, 5)
class Get:
    def __getattr__(self, n): return "asked " + n
show(attrgetter("x", "y"), Get()); print(sorted([3, 1, 2], key=partial(operator.mul, -1)), sorted([(1, "b"), (2, "a")], key=itemgetter(1)), max([o], key=attrgetter("a.b")) is o)

print(pickle.loads(pickle.dumps(itemgetter(1, 2)))([4, 5, 6]), copy.copy(attrgetter("b"))(o))


# ---- copy
class Plain:
    def __init__(self, x): self.x, self.y = x, [x]
def same(a): b = copy.copy(a); return type(b).__name__, b is a, b.__dict__, all(b.__dict__[k] is a.__dict__.get(k) for k in b.__dict__), list(b.__dict__)
a = Plain(1); print(same(a)); a.__dict__["z"] = 3; del a.x; a.x = 4; print(same(a)); b = copy.copy(a); b.x = 9; b.__dict__["n"] = 1; print(a.__dict__, b.__dict__); print(same(O()))
class State(Plain):
    def __getstate__(self): d = self.__dict__.copy(); d.pop("y"); return d
class NoState(Plain):
    def __getstate__(self): return None
class OddState(Plain):
    def __getstate__(self): return ({"only": 1}, {"slot": 2})
class SetState(Plain):
    def __setstate__(self, s): self.got = s
class Both(State):
    def __setstate__(self, s): self.got = s
class OwnNew(Plain):
    def __new__(cls, *a): made.append(a); return super().__new__(cls)
class NewArgs(OwnNew):
    def __getnewargs__(self): return 7, 8
class Reduce(Plain):
    def __reduce__(self): return Plain, (self.x + 1,)
class ReduceEx(Plain):
    def __reduce_ex__(self, p): return Plain, (p,)
class Same(Plain):
    def __reduce__(self): return "Same"
class Copy(Plain):
    def __copy__(self): return "copied"
class SetAttr(Plain):
    def __setattr__(self, n, v): object.__setattr__(self, n, ("set", v))
class GetAttr(Plain):
    def __getattr__(self, n): asked.append(n); raise AttributeError(n)
class Slots:
    __slots__ = "a", "b"
class SlotsDict(Plain):
    __slots__ = "s",
class Lst(list): pass
class Dct(dict): pass
class Num(int): pass
made, asked = [], []
for k in (State, NoState, OddState, SetState, Both, OwnNew, NewArgs, Reduce, ReduceEx, Same, Copy, SetAttr, GetAttr):
    v = k(1); w = copy.copy(v); print(k.__name__, type(w).__name__, w is v, getattr(w, "__dict__", None))
print(made, asked)
v = Slots(); v.a = 1; w = copy.copy(v); print(w.a, hasattr(w, "b")); v = SlotsDict(1); v.s = 2; w = copy.copy(v); print(w.s, w.__dict__)
v = Lst([1]); v.t = 1; w = copy.copy(v); print(w, w.t, type(w).__name__); v = Dct(a=1); v.t = 2; w = copy.copy(v); print(w, w.t); v = Num(5); v.t = 3; w = copy.copy(v); print(w, w.t, type(w).__name__)
e = ValueError("v"); e.t = 1; w = copy.copy(e); print(repr(w), w.t)
class Reg(Plain): pass
copyreg.pickle(Reg, lambda r: (Plain, ("registered",))); print(copy.copy(Reg(1)).x)
import abc
class Abs(abc.ABC):
    @abc.abstractmethod
    def m(self): pass
class Con(Abs):
    def m(self): pass
v = Con(); v.x = 1; w = copy.copy(v); print(type(w).__name__, w.x); Con.__abstractmethods__ = frozenset({"m"}); show(copy.copy, v)
