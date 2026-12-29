# Details of the built-in containers and texts that CPython's own tests look at.
import collections, collections.abc, copy, pickle, sys
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
class Str(str): pass
class Obj: pass
o = Obj(); setattr(o, Str("x"), 1); print(getattr(o, Str("x")), hasattr(o, Str("y")), getattr(o, Str("y"), 7), o.__dict__); delattr(o, Str("x")); print(vars(o)); show("name", getattr, o, 5)
o.__dict__[Str("z")] = 3; print(o.z)
# changes during an iteration
def moved(view):
    d = {0: 0, 1: 1}
    for i in getattr(d, view)(): del d[0]; d[0] = 0
for v in ("keys", "values", "items"): show(v, moved, v)
def grow():
    d = {1: 1}
    for i in d: d[i + 1] = 1
show("grow", grow)
class Evil:
    def __init__(self, h, d): self.h, self.d = h, d
    def __hash__(self): return self.h
    def __eq__(self, other): self.d.clear(); return False
print({"a": 1}.keys().mapping, type({}.values().mapping).__name__)
d = dict(a=1, b=2, c=3); del d["a"]; d["a"] = 1; print(list(d.copy()), list(copy.copy(d)))
n = 0
class Key:
    def __hash__(self):
        global n; n += 1; return 13
    def __eq__(self, other): return self is other
dd = dict.fromkeys(Key() for _ in range(5)); print(n); s = set(dd); s.difference_update(dd); s2 = frozenset(dd); s3 = s2 | s; s4 = set(s2); s4.symmetric_difference_update(s2); d3 = dict.fromkeys(s2); print(n, len(d3), len(s4))
e = Key(); m = {e: 1}; n = 0; m.setdefault(e, 2); print(n)
# sets
f = frozenset("abc"); print(frozenset(f) is f, f.copy() is f, frozenset([]) == frozenset())
class Rep:
    def __repr__(self): return repr(self.v)
for t in (set, frozenset):
    r = Rep(); w = t([r]); r.v = w; print(repr(w))
class Set(set): pass
class Fro(frozenset): pass
for t in (set, Set):
    w = t([frozenset("ab"), 1]); print(set("ab") in w, Set("ab") in w, [] == w); w.discard(set("ab")); print(w); show("remove", w.remove, set("xx")); w.add(frozenset("q")); w.remove(set("q")); print(w)
w = Set("abc"); w.__init__("xyz"); print(sorted(w)); w = set("abc"); w.__init__("de"); print(sorted(w)); show("kw", Set, "abc", a=1); show("kw", Fro, "abc", a=1); show("many", Set, "a", "b"); show("kw", type("L", (list,), {}), "ab", a=1); show("kw", type("T", (tuple,), {}), "ab", a=1)
class KwSet(set):
    def __init__(self, it, tag=None): super().__init__(it); self.tag = tag
class KwList(list):
    def __new__(cls, it, tag=None): x = super().__new__(cls, it); x.tag = tag; return x
print(sorted(KwSet("ab", tag=3)), KwSet("ab", tag=3).tag); show("newkw", KwList, "ab", tag=5)
# collections.abc
class Map(collections.abc.Mapping):
    def __len__(self): return 0
    def __getitem__(self, i): raise KeyError(i)
    def __iter__(self): return iter(())
show("reversed", reversed, Map())
class LS(collections.abc.Set):
    def __init__(self, it=()): self.d = []; [self.d.append(x) for x in it if x not in self.d]
    def __contains__(self, x): return x in self.d
    def __iter__(self): return iter(self.d)
    def __len__(self): return len(self.d)
    def __repr__(self): return "LS(%r)" % self.d
    def __hash__(self): return self._hash()
print(hash(LS([1, 2])) == hash(frozenset([1, 2])), LS([1, 2, 3]) - {1}, sorted({1, 2} - LS([1])), {1} & LS([1, 2]), {5} | LS([1]), {1, 2} ^ LS([1]), {1} <= LS([1, 2]), LS([1]) == {1}, {1} == LS([1]))
class NonCall(collections.abc.Set):
    __contains__ = __iter__ = __len__ = lambda *a: 0
    @classmethod
    def _from_iterable(cls, it): return "from_iterable"
print(isinstance(iter(()), collections.abc.Generator), isinstance(iter([]), collections.abc.Iterator))
P = collections.namedtuple("P", "a b"); print("__weakref__" in dir(P(1, 2)), "__dict__" in dir(P(1, 2)), P(1, 2)._asdict())
# bytes
print(b"%b|%b" % (b"xy", bytearray(b"z")), b"%5b|%-4s|%.1b" % (b"ab", b"c", b"de"), bytearray(b"%b") % b"q"); show("%b", lambda: b"%b" % "x"); show("%b", lambda: b"%b" % 3)
for t in (bytes, bytearray):
    for a in ((0,), ("x",), (1.5,), ([-1],), ([256],), ([sys.maxsize + 1],), ([0.0],), ([None],), ([b"a"],), (None,), (-1,), (0, "ascii"), (b"", "ascii"), ("x", b"ascii"), (sys.maxsize + 1,), ("\xe9", "ascii")): show(f"{t.__name__} {a!r}"[:60], t, *a)
class BA(bytearray):
    def __init__(me, *args, **k): me.extra = k.pop("newarg", 1); super().__init__(*args, **k)
x = BA(4, newarg=2); print(x, x.extra); x = BA(source=b"ab"); print(x)
b = bytearray(b"abc"); it, ex = iter(b), iter(b); list(ex); b.append(9); print(list(it), list(ex)); l = [1, 2]; ex = iter(l); list(ex); l.append(3); print(list(ex))
for q in (b"abc", bytearray(b"abc"), [1, 2, 3], (1, 2, 3), "abc", "a€", range(3)):
    i = iter(q); next(i); j = pickle.loads(pickle.dumps(i)); print(type(j).__name__, list(j), type(i) is type(j))
r = reversed([1, 2, 3]); next(r); j = pickle.loads(pickle.dumps(r)); print(type(j).__name__, list(j))
# str
for t in ("{}{1}", "{1}{}", "{:{}}{1}", "{0:{}}", "{!r}", "{!x}", "{!}", "{", "}", "{0", "{0.}", "{0[}", "{0[]}", "{0[a}", "{!rs}", "{0!r:>{1}}", "{" + "9" * 30 + "}", "{:{:{}}}", "{0]}", "{0[1]x}", "{a}", "{!s:}", "{0!}", "{:}}", "{0[%d]}" % 10**30): show("format " + t[:34], t.format, "Hello", 10)
for t, a in (("%(foo", {}), ("%(foo)s %(bar(foo))s", {"foo": 1, "bar(foo)": 2}), ("%(foo)s", (1,)), ("%", ()), ("%s %s", (1,)), ("%z", 1), ("%*d", (3, 4)), ("%*d", ("3", 4)), ("%.*f", (2, 3.14159)), ("%c", 256), ("%c", "ab"), ("%c", -1), ("%c", 1.5), ("%d", "1"), ("%x", 3.14), ("%o", None), ("%i", 3.9), ("a%", 1), ("%5%", ()), ("x", 1), ("x", {}), ("x", [1])): show(f"% {t} {a!r}", lambda: t % a)
for a in (("a", "b"), (b"a", "x", "y", "z"), (b"a", 5), ("a", "utf8", "x", "y"), (5, "utf8"), (b"\xff", "utf8")): show(f"str{a!r}", str, *a)
for i in (object(), None, "a", 1.5, 10): show("index " + type(i).__name__, lambda: "abc"[i]); show("index " + type(i).__name__, lambda: [1][i]); show("index " + type(i).__name__, lambda: (1,)[i]); show("index " + type(i).__name__, lambda: b"a"[i])
print("abc".__getnewargs__())
class R1:
    def __repr__(self): return Str("r")
    def __str__(self): return Str("s")
print(type(str(R1())).__name__, type(repr(R1())).__name__)
import fractions, decimal
class N:
    def __index__(self): return 10
    def __float__(self): return 2.5
for t in ("%d", "%x", "%o", "%f", "%.1f", "%5d", "%s"):
    for v in (fractions.Fraction(7, 2), decimal.Decimal("3.7"), N(), object): show(t, lambda: (t % v)[:12])
print("%(a(b))s|%%" % {"a(b)": 1}, b"%(k)b %(k)s" % {b"k": b"v"}, "{0[a]}{0[1]}{1.real:{2}}".format({"a": 1, 1: 2}, 3, "04d"), "{a[x y]}".format(a={"x y": 5}), "{!a}".format("\xe9"), "{a.b}".format_map({"a": type("Q", (), {"b": 1})}))
show("map", "{}".format_map, {}); show("map", "{0}".format_map, {}); show("kw", "{a}".format, 1); show("kw", "{}".format); show("m", "{[}".format, 1); show("m", "{a[b}".format, a=1); show("m", "{:{!r}}".format, 1, 2); show("m", "{!\xe9}".format, 1)
