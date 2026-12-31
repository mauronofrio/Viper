"""Named tuples made in every way, the text of strings and addresses."""
from collections import namedtuple
import typing, copy, pickle
P = namedtuple("P", "a b c", defaults=(3,))
class Q(P):
    __slots__ = ()
    def __new__(cls, *a): return super().__new__(cls, *a, 9)
class T(typing.NamedTuple):
    x: int
    y: str = "s"
class U(T):
    pass
print(P(1, 2), P(1, c=2, b=4), Q(1, 2), T(1), U(5, "z"), type(Q(1, 2)), P(1, 2) == (1, 2, 3), hash(P(1, 2)) == hash((1, 2, 3)), P._make([4, 5, 6]), P(1, 2)._replace(b=8), P(1, 2)[1:], U(1).__dict__, P(1,2)._asdict())
print(pickle.loads(pickle.dumps(P(1, 2))), copy.copy(P(1, 2)), P.__new__(P, 7, 8))
for f in (lambda: P(1), lambda: P(1, 2, 3, 4), lambda: P.__new__(int, 1, 2), lambda: P.__new__(5, 1, 2), lambda: P.__new__(tuple, 1, 2), lambda: P(1, 2, z=1)):
    try: print(f())
    except TypeError as e: print(e)
u = U(1); u.k = 4; print(u.k, u)
for s in ("a'b", 'a"b', "a'\"b", "\\", "\n", "\x7f", "é", "\x00", "", "plain ~!", "\ud800"): print(ascii(repr(s)))
o = object(); print(repr(o) == "<object object at 0x%016X>" % id(o) or repr(o) == "<object object at %s>" % hex(id(o)))
class K:
    class In: pass
def show(x): return repr(x).split(" object at ")[0], object.__repr__(x).split(" object at ")[0]
print(show(object()), show(K()), show(K.In()), show(type("W", (), {"__module__": "builtins"})()), show(type("W", (), {"__module__": "other"})()))
