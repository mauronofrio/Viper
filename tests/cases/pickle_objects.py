import pickle, copy, copyreg, enum, collections, datetime, decimal, fractions, functools, io, operator, random, uuid, pathlib, dataclasses, re, sys, array, zlib
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
def rt(x):
    r = [pickle.loads(pickle.dumps(x, p)) for p in range(pickle.HIGHEST_PROTOCOL + 1)]
    assert all(type(y) is type(x) for y in r), r
    return r[-1]
class P:
    def __init__(self, x): self.x = x; self.me = self
    def __repr__(self): return f"P({self.x!r}, {self.me is self})"
class State:
    def __init__(self): self.a, self.b = 1, 2
    def __getstate__(self): return {"a": self.a + 10}
    def __setstate__(self, s): self.__dict__.update(s); self.b = "restored"
class Red:
    def __init__(self, v): self.v = v
    def __reduce__(self): return Red, (self.v * 2,)
class New:
    def __new__(cls, a, *, k=0): o = super().__new__(cls); o.a, o.k = a, k; return o
    def __getnewargs_ex__(self): return (self.a,), {"k": self.k}
class New2(tuple):
    def __new__(cls, a, b): return super().__new__(cls, (a, b))
    def __getnewargs__(self): return tuple(self)
class Slots:
    __slots__ = ("p", "q")
    def __init__(self): self.p = 5
class SlotsDict(Slots): pass
class L(list): pass
class D(dict): pass
class I(int): pass
class S(str): pass
class St(set): pass
class Err(Exception):
    def __init__(self, a, b): super().__init__(a, b); self.extra = 9
class Col(enum.Enum): R = 1; G = "g"
class Fl(enum.IntFlag): A = 1; B = 2
@dataclasses.dataclass
class DC:
    a: int
    b: list = dataclasses.field(default_factory=list)
@dataclasses.dataclass(frozen=True)
class FDC: a: int
NT = collections.namedtuple("NT", "a b")
class Outer:
    class Inner:
        def m(self): return "m"
def func(x): return x + 1
print(rt(P(1)), vars(rt(State())), rt(Red(3)).v, vars(pickle.loads(pickle.dumps(New(1, k=2)))))
print(vars(rt(State())), rt(L([1, 2])), rt(D(a=1)), rt(I(5)), rt(S("x")), rt(St([1])))
l = L([1]); l.tag = "t"; print(rt(l).tag, pickle.loads(pickle.dumps(New2(1, 2))))
s = pickle.loads(pickle.dumps(Slots())); print(s.p, hasattr(s, "q")); s = SlotsDict(); s.z = 1; s = pickle.loads(pickle.dumps(s)); print(s.p, s.z); t(lambda: pickle.dumps(Slots(), 0))
e = rt(Err(1, 2)); print(repr(e), e.args, e.extra); print(repr(rt(KeyError("k"))), repr(rt(OSError(2, "no", "f"))), rt(OSError(2, "no", "f")).filename)
print(rt(Col.R) is Col.R, rt(Col.G), rt(Fl.A | Fl.B), rt(DC(1, [2])), rt(FDC(3)), rt(NT(1, 2)), rt(Outer.Inner()).m())
print(rt(func) is func, rt(len) is len, rt(P) is P, rt(Outer.Inner) is Outer.Inner, rt(int) is int, rt(collections.OrderedDict) is collections.OrderedDict, rt(operator.itemgetter(1))([5, 6]))
print(rt(collections.OrderedDict(b=1, a=2)), rt(collections.Counter("aab")), rt(collections.defaultdict(list, a=[1])), rt(collections.deque([1, 2], 5)), rt(collections.ChainMap({1: 2})))
print(rt(datetime.datetime(2020, 1, 2, 3)), rt(datetime.timedelta(1, 2)), rt(datetime.timezone.utc), rt(datetime.date(2021, 1, 1)), rt(decimal.Decimal("1.50")), rt(fractions.Fraction(1, 3)), rt(uuid.UUID(int=5)), rt(pathlib.PurePosixPath("a/b")))
print(rt(1 + 2j), rt(range(1, 10, 2)), rt(slice(1, 2)), rt(bytearray(b"x")), rt({1, 2}), rt(frozenset([1])), rt(...), rt(NotImplemented), rt(None), rt(2 ** 100), rt(functools.partial(func, 3))(), rt(re.compile("a+", re.I)))
r = random.Random(3); print(rt(r).random() == r.random()); a = []; a.append(a); b = rt(a); print(b[0] is b); x = [1]; y = rt([x, x]); print(y[0] is y[1])
def bad(f):          # the messages are those of pickle.py
    try: f()
    except (AttributeError, pickle.PicklingError, pickle.UnpicklingError, EOFError, ValueError): print("bad")
bad(lambda: pickle.dumps(lambda: 1)); t(lambda: pickle.dumps(x for x in [])); bad(lambda: pickle.loads(b"")); bad(lambda: pickle.loads(b"garbage"))
def local():
    class Loc: pass
    return Loc
bad(lambda: pickle.dumps(local()())); t(lambda: pickle.loads(b"cnomodule\nx\n."))
for v in (P(1), DC(1, []), Col.R, NT(1, 2), Slots(), L([1]), Err(1, 2), func, 1 + 2j, {1}, collections.Counter("a"), datetime.date(2020, 1, 1)): print(pickle.dumps(v, 4))
class Ext(pickle.Pickler):
    def persistent_id(self, o): return "pid" if isinstance(o, P) else None
class ExtU(pickle.Unpickler):
    def persistent_load(self, i): return ("loaded", i)
    def find_class(self, m, n): return super().find_class(m, n)
f = io.BytesIO(); Ext(f).dump([P(1), 2]); f.seek(0); print(ExtU(f).load())
class Reg: v = 1
copyreg.pickle(Reg, lambda o: (func, (41,))); print(pickle.loads(pickle.dumps(Reg())), copy.copy(Reg()))
print(P(1).__reduce_ex__(2)[0].__name__, object().__reduce_ex__(4)[1:], State().__reduce_ex__(2)[2], object.__reduce__(P(1))[0].__name__, P(1).__getstate__()["x"], object().__getstate__())
print(copy.copy(New(1, k=5)).k, copy.deepcopy(New(1, k=5)).k, copy.copy(State()).b, copy.deepcopy(l).tag, copy.deepcopy(e).extra, copy.copy(Red(2)).v)
r = random.Random(1); r2 = copy.copy(r); print(r2.random() == r.random(), copy.deepcopy(r).random() == r.random(), datetime.date.__module__, collections.abc.Mapping.__module__, decimal.Decimal.__module__)
class PD:
    @property
    def a(self): "doc a"; return 1
    b = property(lambda self: 2, doc="doc b")
print(PD.a.__doc__, PD.b.__doc__, rt(list[int]), rt(int | str), copy.copy(dict[str, int]), rt(array.array("i", [1, 2])), rt(zlib.crc32) is zlib.crc32)
