import traceback, sys, operator
def t(n, f):
    try: print(n, f())
    except BaseException as e: print(n, type(e).__name__, str(e)[:170])
class H:
    __slots__ = ("v", "__hash__")
    def __init__(self, v): self.v = v; self.__hash__ = lambda: hash(v)
    def __eq__(self, o): return self.v == o
print(hash(H("a")) == hash("a"), {H("a"): 1}["a"], type(H.__dict__["__hash__"]).__name__)
class H2:
    __slots__ = ("v",)
    def __eq__(self, o): return True
t("h2", lambda: hash(H2())); print(H2.__hash__)
class M(dict):
    def __getattr__(self, k):
        try: return self[k]
        except KeyError: raise AttributeError(k)
m = M(a=1); print(m.a, hasattr(m, "b")); t("miss", lambda: m["zz"]); t("attr", lambda: m.zz); m["__missing__"] = lambda k: 5; t("nomiss", lambda: m["zz"])
class L(list):
    def __getattr__(self, k): print("ask", k); raise AttributeError(k)
l = L([1, 2]); print(l[0], len(l), bool(l), list(iter(l)), l + [3], sorted(l), 1 in l, str(l), hash(M) != 0); print(operator.length_hint(l), [*l], (lambda *a: a)(*l))
class DD(dict):
    def __getattr__(self, k): print("askd", k); raise AttributeError(k)
d = DD(a=1); print(d["a"], dict(d), {**d}, d | {"b": 2}, list(d), len(d), d == {"a": 1}, (lambda **k: k)(**d), repr(d), f"{d}"); t("dk", lambda: d["q"])
kd = {}.keys(); print(frozenset.isdisjoint(frozenset("ab"), "cd"), type(kd).isdisjoint(kd, "a"), type({}.items()).isdisjoint({1: 2}.items(), [(1, 2)]), kd.isdisjoint([1]), {1: 1}.keys().isdisjoint({1}), type(kd).__len__(kd), type(kd).__and__({1: 1, 2: 2}.keys(), {1}))
def two(a, b): pass
def wrap(f, *a):
    here = traceback.extract_stack(limit=1)[-1][1]
    try: f(*a)
    except TypeError as e: return [(x.lineno - here, x.name) for x in traceback.extract_tb(e.__traceback__, limit=2)], [x.name for x in traceback.extract_tb(e.__traceback__)]
print(wrap(two, 1), wrap(lambda: 1, 1), wrap(int, "a", 5, 6), wrap(lambda x: x + "a", 1), wrap(len))
if getattr(__builtins__, "__dict__", None) is not None: __builtins__ = __builtins__.__dict__
print(__builtins__["len"] is len)
class G:
    def __getattr__(self, k): return "made " + k
class G2(dict):
    def __getattr__(self, k):
        try: return object.__getattribute__(self, k)
        except AttributeError as e: return "none " + str(e)
g = G(); t("oga", lambda: object.__getattribute__(g, "x")); print(g.x, G2().zz, G2(a=1).keys()); t("sup", lambda: super(G, g).x); t("sga", lambda: super(G, g).__getattribute__("y"))
class G3(G):
    def __getattribute__(self, k):
        if k == "p": raise AttributeError("p!")
        return super().__getattribute__(k)
print(G3().p, G3().q); t("g3", lambda: object.__getattribute__(G3(), "w"))
