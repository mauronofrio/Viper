# The operators of dict views take any iterable, on either side.
class It:
    def __init__(self, *x): self.x = x
    def __iter__(self): return iter(self.x)
    def __repr__(self): return "It"


class Own(It):
    def __rand__(self, o): return "rand"
    def __ror__(self, o): return "ror"
    def __and__(self, o): return "and"


class Bad:
    def __iter__(self): raise ValueError("no items")


import operator as O
d = {1: 2, 3: 4}
for v in (d.keys(), d.items()):
    for x in (It(1, (1, 2), 9), Own(1), [1, (3, 4)], (1,), "ab", {1: 5}, {1: 2}.items(), {1: 2}.keys(), {1: 2}.values(), iter([1, 1]), (i for i in (3, (3, 4))), range(4), {1, (1, 2)}, frozenset([3]), b"\x01", 5, None, [[]], [(1, [])], Bad(), 1.5):
        for f in (O.and_, O.or_, O.sub, O.xor):
            for a, b in ((v, x), (x, v)):
                if hasattr(x, "__next__"):
                    x2 = [1, 3, (3, 4)]
                    a, b = (v, iter(x2)) if a is v else (iter(x2), v)
                try:
                    r = f(a, b)
                    print(type(r).__name__, sorted(r, key=str) if type(r) is set else r, end="; ")
                except Exception as e:
                    print(type(e).__name__, e, end="; ")
        print()
    try:
        v &= It(1, (1, 2))
        print(type(v), v)
    except Exception as e:
        print(type(e).__name__, e)
try:
    d.values() & [1]
except TypeError as e:
    print(e)
print(d.keys().isdisjoint(It(5)), d.items().isdisjoint(It((1, 2))), d.keys() == It(1, 3), d.keys() == {1, 3})
