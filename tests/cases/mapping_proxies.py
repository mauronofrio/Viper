# The read-only view of a mapping, which is also what a class gives as its __dict__.
import collections, copy, json, pickle, types
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
P = types.MappingProxyType
class A:
    x = 1
    def f(self): pass
d = A.__dict__
print(type(d) is P, type(vars(A)) is P, type(int.__dict__) is P, type(type.__dict__) is P, P.__name__, P.__module__, P)
def put(m, k, v): m[k] = v
def drop(m, k): del m[k]
show("put", put, d, "y", 2); show("del", drop, d, "x"); show("pop", lambda: d.pop("x")); show("update", lambda: d.update(a=1)); show("clear", lambda: d.clear()); show("attr", setattr, d, "q", 1)
print(d["x"], "x" in d, d.get("nope"), d.get("nope", 5), "nope" in d, hasattr(A, "y"), [k for k in d if k[0] != "_"], sorted(k for k, v in d.items() if v == 1), bool(d), len(d) > 2)
show("key", lambda: d["nope"])
A.late = 5; print("late" in d, dict(d)["late"], {**d}["late"], (d | {"late": 6})["late"])
src = {"a": 1, "b": 2}; p = P(src); print(p, repr(p), str(p), len(p), list(p), list(reversed(p)), list(p.keys()), list(p.values()), list(p.items()), p == src, src == p, p == P(src), p != {}, p == P({}))
src["c"] = 3; print(p["c"], p | {"d": 4}, {"d": 4} | p, type(p | p).__name__, p.copy(), type(p.copy()).__name__, p | P({"z": 0}))
def ior(a, b): a |= b; return a
show("ior", ior, p, {"q": 1}); show("ior", lambda: ior({"q": 1}, p)); show("hash", hash, p); show("list", P, [1]); show("tuple", P, (1,)); show("int", P, 5); show("none", P); show("many", P, {}, {}); show("kw", lambda: P(mapping={"k": 1})); show("kw", lambda: P(other={}))
show("json", json.dumps, p); show("pickle", pickle.dumps, p); show("copy", copy.copy, p); show("base", type, "X", (P,), {}); show("lt", lambda: p < p); show("get", p.get); show("get", p.get, 1, 2, 3); show("keys", p.keys, 1)
print(isinstance(p, dict), isinstance(p, collections.abc.Mapping), isinstance(p, collections.abc.MutableMapping), callable(p), P[int, str], "%(a)s" % p, "{a}".format_map(p))
def kw(**k): return k
print(kw(**p), dict(p), collections.ChainMap({}, p)["a"], sorted(n for n in dir(p) if n[0] != "_"))
class M(collections.abc.Mapping):
    def __getitem__(self, k): return "got" + k
    def __iter__(self): return iter("ab")
    def __len__(self): return 2
    def __hash__(self): return 7
m = P(M()); print(m["a"], list(m), len(m), hash(m), "z" in m, list(m.items()), m.get("q")); show("copy", lambda: m.copy()); show("rev", lambda: reversed(m)); show("or", lambda: m | {})
o = P(collections.OrderedDict(b=1, a=2)); print(o, list(reversed(o)), o == collections.OrderedDict(a=2, b=1), o == dict(a=2, b=1))
match p:
    case {"a": n, **rest}: print("match", n, rest)
print({"a": 1}.keys().mapping, type({}.values().mapping).__name__, {"a": 1}.items().mapping["a"])
print(isinstance(A.__dict__["f"], types.FunctionType), P({}) or "empty")
