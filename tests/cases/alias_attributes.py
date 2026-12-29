# What an alias takes from its class, starred aliases, descriptors of a metaclass, notes of __set_name__.
import copy, itertools, pickle, collections.abc, enum
from typing import NamedTuple, Tuple, TypeVar, ParamSpec, TypeVarTuple, NoDefault
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e, getattr(e, "__notes__", ""))
    else: print(label, r)
t = list[int]; a = t(); t.append(a, "foo"); print(a, t.__getitem__(a, 0), t.__len__(a), t.__name__, t.__doc__ == list.__doc__, t.__class__.__name__)
show("bases", lambda: t.__bases__); show("copy", lambda: t.__copy__); show("eq", lambda: t.__eq__([1], [1]))
s, = tuple[int, ...]; print(s, copy.copy(s) == s, copy.deepcopy(s) == s, pickle.loads(pickle.dumps(s)) == s, type(iter(t)).__name__)
class MyType(type): pass
for x in (lambda: MyType[int], lambda: type[int], lambda: enumerate[int], lambda: itertools.chain[int], lambda: collections.abc.Sized[int], lambda: collections.abc.Hashable[int], lambda: collections.abc.Set[int], lambda: int[int], lambda: map[int], lambda: reversed[int]): show("sub", x)
class Meta(type):
    @property
    def fixed(self): return "from meta"
    @property
    def both(self): return self._b
    @both.setter
    def both(self, v): self._b = v * 2
class W(metaclass=Meta): pass
show("fixed", setattr, W, "fixed", 1); print(W.fixed, "fixed" in W.__dict__); W.both = 4; print(W.both, W._b); show("del", delattr, W, "fixed")
class Bad:
    def __set_name__(self, owner, name): raise ValueError("no")
def plain():
    class K: attr = Bad()
def nt():
    class K(NamedTuple): attr = Bad()
show("plain", plain); show("nt", nt)
print(issubclass(Tuple, Tuple), issubclass(tuple, Tuple)); show("sub", issubclass, 5, int); show("sub", issubclass, 5, (int, str)); show("sub", issubclass, 5, 6)
class Entries:
    def __mro_entries__(self, bases): return None
def bad_entries():
    class A(list, Entries()): pass
show("entries", bad_entries)
for k in (TypeVar, ParamSpec, TypeVarTuple): show("base", type, "X", (k,), {}); show("inst", type, "X", (k("T"),), {})
print(type(NoDefault)() is NoDefault, NoDefault, pickle.loads(pickle.dumps(NoDefault)) is NoDefault); show("nd", setattr, NoDefault, "x", 1); show("nd", type(NoDefault), 1)
class HasLen:
    def __getitem__(self, i): return i
show("rev", reversed, HasLen())
