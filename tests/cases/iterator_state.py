# Iterators of the built-in types: length_hint, copy, pickle, __setstate__, and what they do once they are finished.
import copy
import operator
import pickle
import struct
from collections import OrderedDict, deque


def tell(f, *a):
    try:
        print(f(*a))
    except Exception as e:
        print(type(e).__name__, e)


class Seq:
    def __init__(self, n): self.n = n

    def __getitem__(self, i):
        if i >= self.n:
            raise IndexError(i)
        return i * 10

    def __len__(self): return self.n


made = {
    "list": lambda: iter([1, 2, 3]), "tuple": lambda: iter((1, 2, 3)), "str": lambda: iter("aé€"), "ascii": lambda: iter("abc"), "bytes": lambda: iter(b"abc"),
    "bytearray": lambda: iter(bytearray(b"abc")), "range": lambda: iter(range(3, 9, 2)), "long": lambda: iter(range(10**20, 10**20 + 3)),
    "dict": lambda: iter({1: 2, 3: 4, 5: 6}), "values": lambda: iter({1: 2, 3: 4, 5: 6}.values()), "items": lambda: iter({1: 2, 3: 4, 5: 6}.items()), "set": lambda: iter({1, 2, 3}),
    "frozenset": lambda: iter(frozenset((1, 2, 3))), "sequence": lambda: iter(Seq(3)),
    "rlist": lambda: reversed([1, 2, 3]), "rtuple": lambda: reversed((1, 2, 3)), "rstr": lambda: reversed("aé€"), "rbytes": lambda: reversed(b"abc"), "rrange": lambda: reversed(range(3, 9, 2)),
    "rlong": lambda: reversed(range(10**20, 10**20 + 3)), "rdict": lambda: reversed({1: 2, 3: 4, 5: 6}), "rvalues": lambda: reversed({1: 2, 3: 4, 5: 6}.values()), "ritems": lambda: reversed({1: 2, 3: 4, 5: 6}.items()),
    "rsequence": lambda: reversed(Seq(3)), "deque": lambda: iter(deque((1, 2, 3))),
    "enumerate": lambda: enumerate("abc", 5), "zip": lambda: zip([1, 2, 3], "abc"), "strict": lambda: zip([1, 2, 3], (4, 5, 6), strict=True), "map": lambda: map(str, [1, 2, 3]),
    "map2": lambda: map(max, (1, 5, 3), range(2, 5)), "filter": lambda: filter(None, [1, 0, 2, 3]),
}
chained = ("enumerate", "zip", "strict", "map", "map2", "filter")
for name, make in made.items():
    if name in chained:
        continue
    it = make()
    print(name, type(it).__name__, operator.length_hint(it, -1), hasattr(it, "__length_hint__"), hasattr(it, "__setstate__"), hasattr(type(it), "__length_hint__"))
    for used in range(4):
        if used:
            next(it)
        plain = pickle.dumps(it, 0)
        print("  ", used, operator.length_hint(it, -1), [list(pickle.loads(pickle.dumps(it, p))) for p in (0, 2, 4)], list(copy.copy(it)), b"_viper" in plain or b"_reduce" in plain)
    print("  ", next(it, "end"), next(it, "end"), operator.length_hint(it, -1), list(copy.deepcopy(it)))
for name in chained:                    # a copy goes on with the same iterators
    it = made[name]()
    print(name, operator.length_hint(it, -1), hasattr(it, "__setstate__"), next(it), [pickle.loads(pickle.dumps(it, p)).__next__() for p in (0, 2, 4)])
    other = copy.copy(it)
    print(next(other), list(it), list(other), list(copy.copy(it)))
for name in ("list", "tuple", "str", "bytes", "range", "rlist", "rtuple", "sequence"):
    print(name, end=" ")
    for at in (-5, -1, 0, 1, 2, 3, 99):
        it = made[name]()
        it.__setstate__(at)
        print(list(it), end=" ")
    print()
for name in ("list", "tuple", "str", "bytes", "rlist", "rtuple", "sequence", "dict", "set", "enumerate", "zip", "map", "filter", "range"):
    it = made[name]()
    next(it)
    print(name, [x if type(x) in (tuple, int, bool, type(None)) and "object at" not in repr(x) else type(x).__name__ for x in it.__reduce__()][1:])

it = reversed(deque((1, 2, 3)))
print(operator.length_hint(it), next(it), operator.length_hint(it), type(it).__name__)

# a finished iterator stays finished
data = [1]
it = iter(data)
print(list(it), data.append(2), list(it), operator.length_hint(it))
s = Seq(1)
it = iter(s)
print(list(it), setattr(s, "n", 5), list(it))
calls = iter([1, 2, 0, 3])
it = iter(lambda: next(calls), 0)
print(list(it), list(it), next(calls))
data = [1, 2, 3, 4]
it = reversed(data)
print(next(it), data.__delitem__(slice(1, None)), operator.length_hint(it), list(it), data.extend([5, 6, 7, 8]), list(it))
d = {1: 2, 3: 4}
it = iter(d)
d[5] = 6
print(operator.length_hint(it))
tell(next, it)
it = iter({1, 2})
tell(it.__setstate__ if hasattr(it, "__setstate__") else len, it)

it = struct.iter_unpack(">H", bytes(6))
print(operator.length_hint(it), next(it), operator.length_hint(it), type(it).__name__, list(it), operator.length_hint(it))
tell(type(it))
tell(type(iter([])))
tell(type(iter({})))


class Hint:
    def __init__(self, v): self.v = v

    def __length_hint__(self):
        if isinstance(self.v, type):
            raise self.v("no")
        return self.v


for v in (5, 0, -1, "x", NotImplemented, TypeError, ValueError):
    tell(operator.length_hint, Hint(v), 7)
tell(operator.length_hint, [], "x")
print(object.__new__.__self__, int.__new__.__self__, list.__new__.__self__, dict.__new__.__self__, Seq.__new__.__self__)
