import collections, copy
from collections import *
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
def d3(): return deque([1, 2, 3])
def m(f):
    d = d3(); r = f(d); return r, d
for f in (lambda d: d.append(4), lambda d: d.appendleft(0), lambda d: d.pop(), lambda d: d.popleft(), lambda d: d.extend("ab"), lambda d: d.extendleft("ab"), lambda d: d.rotate(1), lambda d: d.rotate(-1), lambda d: d.rotate(), lambda d: d.rotate(7), lambda d: d.reverse(), lambda d: d.clear(), lambda d: d.insert(1, 9), lambda d: d.insert(-1, 9), lambda d: d.insert(99, 9), lambda d: d.remove(2), lambda d: d.remove(5), lambda d: d.index(3), lambda d: d.index(3, 0, 1), lambda d: d.index(7), lambda d: d.count(2), lambda d: d[0], lambda d: d[-1], lambda d: d[3], lambda d: d[0:1], lambda d: d["a"], lambda d: d.__setitem__(0, 5), lambda d: d.__setitem__(5, 5), lambda d: d.__delitem__(1), lambda d: d.__delitem__(9), lambda d: d.__iadd__([4]), lambda d: d.__imul__(2), lambda d: d.extend(d), lambda d: d.copy(), lambda d: d.maxlen, lambda d: list(reversed(d)), lambda d: d + d, lambda d: d + [1], lambda d: d * 2, lambda d: 2 * d, lambda d: 2 in d, lambda d: len(d), lambda d: bool(d), lambda d: hash(d), lambda d: d == deque([1, 2, 3]), lambda d: d == [1, 2, 3], lambda d: d < deque([1, 3]), lambda d: d != deque(), lambda d: sum(d), lambda d: [*d], lambda d: str(d), lambda d: next(iter(d)), lambda d: d.nope): t(lambda: m(f))
for f in (lambda: deque(maxlen=2), lambda: deque(range(5), 2), lambda: deque(range(5), maxlen=2) + deque([9]), lambda: deque([1], maxlen=-1), lambda: deque([1], "a"), lambda: deque(5), lambda: deque().pop(), lambda: deque().popleft(), lambda: deque(maxlen=0).append(1), lambda: deque([1, 2], 2).insert(0, 3), lambda: deque("abc", 2) * 3, lambda: deque(maxlen=None), lambda: copy.copy(deque([1, [2]], 3)), lambda: copy.deepcopy(deque([1, [2]], 3)), lambda: deque([1, 2]).__reduce__()[:3], lambda: deque(iterable=[1]), lambda: deque([1], 2, 3)): t(f)
x = deque([1, 2], 2); x.append(3); x.appendleft(0); x.extend([7, 8, 9]); x += [5]; print(x); x.maxlen
t(lambda: setattr(x, "maxlen", 3)); r = deque(); r.append(r); print(r)
def mut():
    d = d3()
    for v in d: d.append(v)
t(mut)
class DQ(deque):
    def __init__(self, *a): super().__init__(*a); self.tag = "T"
    def append(self, v): super().append(v * 10)
q = DQ([1]); q.append(2); print(q, q.tag, len(q), isinstance(q, deque), copy.copy(q), q + deque([1]), type(deque), deque.__name__, deque.__module__)
D = DQ; print([type(z).__name__ for z in (q, q.copy(), iter(q), reversed(q))])
O = OrderedDict
o = O([("a", 1), ("b", 2), ("c", 3)]); o.move_to_end("a"); print(o, o.popitem(), o.popitem(last=False), o); o["z"] = 1; o.move_to_end("z", last=False); print(o, list(reversed(o)), o == {"c": 3, "z": 1}, O(a=1, b=2) == O(b=2, a=1), O(a=1, b=2) == O(a=1, b=2), O(a=1) | {"b": 2}, O.fromkeys("ab", 0), O(a=1).copy())
t(lambda: O().popitem()); t(lambda: O(a=1).move_to_end("x")); t(lambda: O(a=1).pop("q")); t(lambda: O(a=1).pop("q", 5)); t(lambda: O(a=1).setdefault("n")); t(lambda: list(reversed(O(a=1, b=2).items()))); t(lambda: O(O(x=1), y=2)); print(O())
class LRU(O):
    def __getitem__(self, k): v = super().__getitem__(k); self.move_to_end(k); return v
    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        if len(self) > 2: del self[next(iter(self))]
l = LRU(); l["a"] = 1; l["b"] = 2; l["a"]; l["c"] = 3; print(list(l.keys()), type(l.copy()).__name__)
f = defaultdict(list); f["a"].append(1); f["b"]; print(f, f.get("q"), "q" in f, f.default_factory, f.copy(), f == {"a": [1], "b": []}, defaultdict(int, a=1) | {"b": 2}, {"b": 2} | defaultdict(int, a=1), defaultdict(None, {1: 2}))
t(lambda: defaultdict(None)["x"]); t(lambda: defaultdict(5)); t(lambda: defaultdict(lambda: 7)["k"]); t(lambda: f.__missing__("new")); print(f, type(f.copy()).__name__); f.default_factory = None; t(lambda: f["zz"])
c = Counter("abracadabra"); print(c, c.most_common(2), c["q"], c.total(), sorted(c.elements())[:4], c - Counter("aab"), c + Counter("z"), c & Counter("aab"), c | Counter("zz"), +Counter(a=-1, b=2), -Counter(a=-1, b=2))
c.subtract("aaaaaaz"); print(c, c == Counter(c), Counter(a=0) == Counter(), Counter(a=1) <= Counter(a=2), Counter(a=1) < Counter(a=1), Counter(a=1) != Counter(b=1)); c += Counter("q"); c -= Counter("q"); print(c); del c["nothing"]; c.update({"b": 5}, x=2); print(c, Counter(a=1).copy(), Counter([1, 1]), Counter(None), Counter({"a": "x"} and [])); t(lambda: Counter.fromkeys("a")); t(lambda: Counter(a=1).update(1, 2)); t(lambda: Counter(5))
h = ChainMap({"a": 1}, {"a": 2, "b": 3}); print(h, h["a"], h["b"], len(h), list(h), dict(h), h.maps, h.parents, h.new_child({"c": 1}), h.new_child(z=1), isinstance(h, dict), h == {"a": 1, "b": 3}, h | {"q": 1}, bool(ChainMap()), h.get("n", 0)); t(lambda: h["zz"]); h["n"] = 1; del h["n"]; t(lambda: h.pop("b")); t(lambda: h.__delitem__("b")); print(h.pop("a"), h, h.copy(), ChainMap.fromkeys("ab"))
P = namedtuple("P", "x y", defaults=[5]); p = P(1); print(p, p.x, p[1], P(y=1, x=2), p._replace(x=9), p._asdict(), P._fields, P._field_defaults, P._make([3, 4]), p == (1, 5), hash(p) == hash((1, 5)), P.__doc__, P.x.__doc__, P.__name__, P.__module__, P.__qualname__, P.__match_args__, copy.copy(p), p + (1,), sorted([P(2), P(1)]), P.__slots__, p.__getnewargs__(), P.__new__.__defaults__)
for f in (lambda: P(), lambda: P(1, 2, 3), lambda: P(1, z=2), lambda: P(1, x=2), lambda: p._replace(q=1), lambda: P._make([1]), lambda: namedtuple("A", "a a"), lambda: namedtuple("A", "_a"), lambda: namedtuple("A", "class"), lambda: namedtuple("1A", "a"), lambda: namedtuple("A", "a class a _b 1", rename=True)._fields, lambda: namedtuple("A", "a, b", module="mod").__module__, lambda: namedtuple("A", "a", defaults=(1, 2)), lambda: setattr(p, "x", 1), lambda: setattr(p, "new", 1), lambda: namedtuple("E", [])(), lambda: copy.replace(p, x=3), lambda: P.__annotations__): t(f)
class P3(namedtuple("P3", "a b")):
    __slots__ = ()
    def __new__(cls, a, b=2): return super().__new__(cls, a, b)
    @property
    def s(self): return self.a + self.b
    def __str__(self): return "P3!"
print(P3(1), repr(P3(1)), P3(1).s, P3(1)._replace(a=5).s, type(P3(1)._replace(a=5)).__name__); a, b = P3(3, 4); print(a, b)
match P(1, 2):
    case P(x, y): print("m", x, y)
u = UserDict(a=1); u["b"] = 2; print(u, len(u), "a" in u, u.data, u.copy(), u | {"c": 1}, u.get("z", 3), type(u.copy()).__name__, u == {"a": 1, "b": 2}); t(lambda: u["zz"])
w = UserList([3, 1, 2]); w.sort(); w += [5]; print(w, w[0:2], type(w[0:2]).__name__, w + [1], [0] + w, w * 2, w == [1, 2, 3, 5], w.index(3), w.pop())
s = UserString("Hello"); print(s, s.upper(), s + "x", "x" + s, s[1:3], type(s.upper()).__name__, len(s), s == "Hello", "ell" in s, s.data, s * 2, s.split("l"), hash(s) == hash("Hello"), isinstance(s, str), s % (), s.encode())
print(sorted(collections.__all__), collections.abc.Mapping.__name__, isinstance(deque(), collections.abc.MutableSequence), isinstance(O(), collections.abc.Mapping))
