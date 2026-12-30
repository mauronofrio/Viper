from typing import Dict, Tuple
class cy:
    compiled = False
    @staticmethod
    def f(x): return x
class am(Dict[int, int]):
    if cy.compiled:
        _index: int
        def __cinit__(self): self._index = 0
    else:
        _index: int = 0
    @cy.f
    def _add(self: "am", key, /) -> object:
        val: int = self._index
        self._index += 1
        sd: dict = self
        sd[key] = val
        return val
    def get_anon(self: "am", obj: object, /) -> Tuple[int, bool]:
        sd: dict = self
        i: int = id(obj)
        if i in sd: return sd[i], True
        else: return self._add(i), False
    def __missing__(self, key, /): return self._add(key)
a = am(); print(a[5], a[6], a[5], a.get_anon("x"), a.get_anon("x"), a._index, dict(a)[5])
class D(dict):
    def __iter__(self): return self.kids()
    def kids(self):
        if "f" not in self: return
        yield 1
d = D(a=1); print("a" in d, list(d), "f" in d, len(d), d.get("a"), sorted(d.keys())); d["f"] = 2; print(list(d), dict(d), "q" in d)
class E(list):
    def __iter__(self): return iter([9])
e = E([1, 2]); print(1 in e, 9 in e, list(e), sum(e), max(e), [*e], tuple(e), sorted(e))
class F(set):
    def __iter__(self): return iter([9])
f = F([1, 2]); print(1 in f, 9 in f, list(f), f | {3}, len(f))
class G(str):
    def __iter__(self): return iter("zz")
g = G("abc"); print("a" in g, "z" in g, list(g), "".join(g))
class H(tuple):
    def __iter__(self): return iter([9])
h = H((1, 2)); print(1 in h, 9 in h, list(h), h + (1,), h.index(1), h.count(9))
import typing
class J:
    if len("a") == 2: q: int
    else: w: str = "z"
    try: r: float = 1.0
    except E: pass
print(J.__annotations__, typing.get_type_hints(J))
class JJ:
    if len("a") == 2: q: int
print(JJ.__annotations__)
