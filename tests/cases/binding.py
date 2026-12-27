import operator, functools
class G:
    cat = operator.add
    ln = len; srt = sorted; up = str.upper
    sf = staticmethod(lambda a, b: a + b)
    lam = lambda self, x: x
    def __init__(s): s.own = lambda x: x * 2
g = G(); print(G.cat(1, 2), g.sf(1, 2), g.lam(5), g.own(4))
print(g.cat(1, 2), G().ln([1]), g.srt([2, 1]))
class Base: pass
class Mid(Base): pass
class Leaf(Mid): pass
print([c.__name__ for c in Leaf.mro()], Base.__subclasses__() == [Mid], Leaf.__subclasses__(), [c.__name__ for c in type.mro(Mid)])
for f in (str.upper, list.append, object.__repr__):
    try: f()
    except TypeError as e: print("TypeError")
class PB:
    @property
    def v(self): return self._v
    @v.setter
    def v(self, x): self._v = x
class PD(PB):
    @property
    def v(self): return super().v + 1
    @v.setter
    def v(self, x): super(PD, PD).v.__set__(self, x * 2)
o = PD(); o.v = 5; print(o.v, PB.v.fget(o), PB.v.__get__(o), super(PD, PD).v is PB.v, PB.v.fset is not None, PB.v.fdel)
import typing, collections
class Url(typing.NamedTuple("Url", [("scheme", typing.Optional[str]), ("host", str)])):
    def __new__(cls, scheme=None, host=None): return super().__new__(cls, scheme, (host or "").lower())
    @property
    def both(self): return self.scheme, self.host
u = Url("http", "EX"); print(u, u.both, u == ("http", "ex"), u._replace(scheme="ftp"), Url._fields, isinstance(u, tuple), Url(host="Q")[1])
class Pt(collections.namedtuple("Pt", "x y", defaults=[7])):
    __slots__ = ()
    def __new__(cls, x, y=1): return super(Pt, cls).__new__(cls, x + 1, y)
print(Pt(1), Pt(1).x, Pt._make([5, 6]), Pt(1)._asdict())
class NC: pass
class YC:
    def __call__(self): return "called"
print([hasattr(x, "__call__") for x in ([], 1, "s", {}, NC(), YC(), NC, len, print, (lambda: 1), [].append)], hasattr(NC(), "mro"), hasattr([], "__subclasses__"), len.__call__([1]), NC.__call__().__class__.__name__, YC().__call__())
from collections.abc import Callable
print([isinstance(x, Callable) for x in ([], 1, NC(), YC(), NC, len, (lambda: 1), "s".upper)])
e = ValueError("v"); e.add_note("n1"); e.add_note("n2"); print(e.__notes__, hasattr(ValueError(), "__notes__"))
