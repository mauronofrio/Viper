# The bytes of protocols 4 and 5 are those of CPython, and every hook is called.
import collections, copyreg, datetime, decimal, enum, functools, hashlib, io, operator, pickle, random, uuid, weakref
def show(f, *a):
    try: r = f(*a)
    except Exception as e: print(type(e).__module__, type(e).__name__, str(e).split(" at 0x")[0], e.__context__ is None)
    else: print(r)
def both(name, x):
    for p in (4, 5):
        b = pickle.dumps(x, p); f = io.BytesIO(); pickle.dump(x, f, p); assert f.getvalue() == b
        f.write(b"rest"); f.seek(0); y = pickle.load(f); assert f.read() == b"rest"; z = pickle.loads(bytearray(b)); assert type(y) is type(x) and type(z) is type(x)
        print(name, p, len(b), hashlib.md5(b).hexdigest()[:8], b[:60] if len(b) < 200 else "")
class A: pass
class B(A):
    def __init__(s): s.x = 1; s.y = [s.x, "x!"]; s.z = {"k": s}
class Sl: __slots__ = ("a", "b", "__weakref__")
class SlD(Sl): pass
class St:
    def __getstate__(s): return (1, "two")
    def __setstate__(s, v): s.v = v
class Neg:
    def __getstate__(s): return None
class Ex:
    def __new__(c, *a, **k): o = object.__new__(c); o.got = (a, k); return o
    def __getnewargs_ex__(s): return (1, 2), {"q": 3}
class Li(list): pass
class Di(dict): pass
class Nm(collections.namedtuple("Nm", "a b")): pass
class Col(enum.Enum): R = 1
class Fake:
    @property
    def __class__(s): return A
class Outer:
    class In:
        def meth(s): pass
        @classmethod
        def cm(s): pass
sl = Sl(); sl.a = 5; sd = SlD(); sd.a = 1; sd.w = 2; li = Li([1, 2]); li.t = 1; di = Di(a=1); one = Li([1]); at = A(); at.d = at.__dict__["e"] = 1
s1 = "shared"; t1 = (s1, s1); rec = []; rec.append((rec, 1)); rt = ([],); rt[0].append(rt); r4 = ([], 1, 2, 3); r4[0].append(r4); fz = A(); fz.f = frozenset([fz]); rd = {}; rd["me"] = rd
for name, x in (("none", None), ("ints", [0, 1, 255, 256, 65535, 65536, -1, 2**31 - 1, 2**31, -2**31, -2**31 - 1, 2**62, -2**63, 2**63, -2**64, 2**2100, -128, -32769 * 65536, 2**39, -2**39]), ("floats", [0.0, -0.0, 1.5, float("inf"), 1e-300]), ("bools", (True, False)),
                ("strs", ["", "a", "é", "\ud800", "😀", "x" * 255, "x" * 256, s1, s1]), ("bytes", [b"", b"ab", b"x" * 256, bytearray(b"q"), bytearray()]), ("tuples", ((), (1,), (1, 2), (1, 2, 3), (1, 2, 3, 4), t1, t1)),
                ("sets", [{1}, set(), frozenset(), frozenset([5]), set(range(1000)), set(range(1001)), frozenset(range(2000))]), ("dicts", [{}, {1: 2}, {1: 2, "a": None}]), ("l999", list(range(999))), ("l1000", list(range(1000))), ("l1001", list(range(1001))), ("d1000", dict.fromkeys(range(1000))), ("d1001", dict.fromkeys(range(1001))),
                ("rec", rec), ("rectuple", rt), ("rec4", r4), ("recdict", rd), ("recfz", fz), ("big", ["y" * 70000, b"z" * 65536, "w" * 65535, bytearray(66000), 1]), ("frames", [str(i) for i in range(30000)]), ("obj", B()), ("many", [B() for _ in range(5)]), ("empty", A()), ("at", at), ("slots", sl), ("slotsd", sd), ("state", St()), ("neg", Neg()), ("ex", Ex(9)),
                ("li", li), ("one", one), ("di", di), ("nm", Nm(1, 2)), ("enum", Col.R), ("cls", A), ("inner", Outer.In), ("meth", Outer.In.meth), ("bound", Outer.In.cm), ("func", show), ("len", len), ("types", [int, type(None), type(...), type(NotImplemented), type, object]), ("ell", [..., NotImplemented]),
                ("cx", 1j), ("dt", [datetime.date(2020, 1, 2), datetime.timedelta(1)]), ("dec", decimal.Decimal("1.5")), ("od", collections.OrderedDict(a=1, b=2)), ("cnt", collections.Counter("aab")), ("dd", collections.defaultdict(list, {1: [2]})), ("dq", collections.deque([1, 2], 3)), ("part", functools.partial(int, base=2)), ("exc", ValueError("a", 1)), ("range", range(3)), ("uuid", uuid.UUID(int=3)), ("ig", operator.itemgetter(1, 2))): both(name, x)
x = pickle.loads(pickle.dumps(fz)); print(next(iter(x.f)) is x); x = pickle.loads(pickle.dumps(rt)); print(x[0][0] is x); x = pickle.loads(pickle.dumps(Ex(9))); print(x.got); x = pickle.loads(pickle.dumps(St())); print(x.v); print(pickle.loads(pickle.dumps(li)).t, pickle.loads(pickle.dumps(B())).z)if 0 else None
# hooks
class P(pickle.Pickler):
    def persistent_id(s, o): return ("pid", o.n) if isinstance(o, Ext) else None
class U(pickle.Unpickler):
    def persistent_load(s, pid): return "loaded %r" % (pid,)
    def find_class(s, m, n): print("find", m, n); return super().find_class(m, n)
class Ext:
    def __init__(s, n): s.n = n
f = io.BytesIO(); P(f).dump([Ext(1), A(), Ext("x")]); print(f.getvalue()); f.seek(0); print(type(U(f).load()[1])); f.seek(0); print(U(f).load()[0]); f.seek(0); show(pickle.load, f); show(pickle.loads, f.getvalue())
class R(pickle.Pickler):
    def reducer_override(s, o): print("over", getattr(o, "__name__", type(o).__name__)); return (str, ("made",)) if isinstance(o, Ext) else NotImplemented
f = io.BytesIO(); R(f, 5).dump([Ext(1), A, 1, "s", {2: 3}]); print(pickle.loads(f.getvalue()))
class T(pickle.Pickler): dispatch_table = {Ext: lambda o: (list, ((o.n,),))}
f = io.BytesIO(); T(f).dump(Ext(5)); print(pickle.loads(f.getvalue())); copyreg.pickle(Ext, lambda o: (tuple, ([o.n, 1],))); print(pickle.loads(pickle.dumps(Ext(6)))); del copyreg.dispatch_table[Ext]
f = io.BytesIO(); p = pickle.Pickler(f); p.dump(s1); n = f.tell(); p.dump([s1]); print(f.getvalue()[n:]); p.clear_memo(); n = f.tell(); p.dump([s1]); print(f.getvalue()[n:]); f.seek(0); u = pickle.Unpickler(f); print(u.load(), u.load(), u.load()); show(u.load)
copyreg.add_extension("__main__", "A", 77); print(pickle.dumps(A)); print(pickle.loads(pickle.dumps(A))); copyreg.remove_extension("__main__", "A", 77)
# errors
def local():
    class L: pass
    return L
g = lambda: 1
class Bad:
    def __init__(s, r): s.r = r
    def __reduce__(s): return s.r
for r in (5, (), (1,), (int,), (int, 5), (1, ()), (int, (), None, 5), (int, (), None, None, 5), (int, (), None, None, None, 5), (int, (), 1, None, None, None, 7), "nope", "A"): show(pickle.dumps, Bad(r))
for o in (g, local(), local()(), (i for i in ()), io, open, weakref.ref(A), [1, (2, {3: g})]): show(lambda: type(pickle.dumps(o)))
Renamed = A; A2 = type("A", (), {}); show(pickle.dumps, A2); show(pickle.dumps, 1, 9); show(pickle.loads, "text"); show(pickle.loads, 5); show(pickle.Pickler, 5); show(pickle.Unpickler, 5); show(pickle.dump, 1, 5)
deep = []
for i in range(100000): deep = [deep]
try: pickle.dumps(deep)
except RecursionError: print("RecursionError")
for b in (b"\x80\x04h\x05.", b"\x80\x04]r\xff\x00\x00\x00j\x01\x00\x00\x00.", b"(K\x01K\x02K\x03d.", b"}(K\x01u.", b"K\x01)R.", b"cbuiltins\nint\nK\x01R.", b"K\x01)\x81.", b"cbuiltins\nint\nK\x01\x81.", b"K\x01K\x02\x93.", b"\x80\x04\x95\xff\x00\x00\x00\x00\x00\x00\x00N.", b"\x8b\xff\xff\xff\xff.", b"I01\nI00\nL12L\nF1.5\nS'a\\n'\nVx\\u00e9\n(tI7\n0.", b"(cbuiltins\nint\nS'12'\no.", b"(S'12'\nibuiltins\nint\n.", b"U\x02\xe9a.", b"}K\x01b.", b"\x97.", b"Pab\n.", b"]K\x012e.", b"N2\x86.", b"p-1\n.", b"\x80\x04\x8c\x02\xff\xfe.", b"cos\n\n."): show(pickle.loads, b)
print(pickle.loads(b"U\x02\xe9a.", encoding="latin1"), pickle.loads(b"U\x02\xe9a.", encoding="bytes"), pickle.PicklingError, pickle.Pickler, pickle.Unpickler)
r = random.Random(4)
def make(d):
    k = r.randrange(12 if d < 5 else 6)
    if k < 6: return [None, r.randrange(-10**r.randrange(25), 10**12), r.random(), "k%d" % r.randrange(9), b"xy" * r.randrange(1, 4), bool(r.randrange(2))][k]
    v = [make(d + 1) for _ in range(r.randrange(5))]
    if k == 11: o = A(); o.v = v; o.w = len(v); return o
    return v if k < 8 else tuple(v) if k < 10 else {i: x for i, x in enumerate(v)}
def flat(x): return (x.v, x.w).__repr__() if 0 else repr({k: flat(v) for k, v in vars(x).items()}) if isinstance(x, A) else repr([flat(v) for v in x]) if isinstance(x, (list, tuple)) else repr({k: flat(v) for k, v in x.items()}) if isinstance(x, dict) else repr(x)
h = hashlib.md5()
for _ in range(400): v = make(0); w = pickle.loads(pickle.dumps(v)); assert flat(v) == flat(w); h.update(flat(v).encode()); h.update(b"%d" % len(pickle.dumps(w)))
print(h.hexdigest())
