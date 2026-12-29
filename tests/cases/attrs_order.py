"""Attributes and small dicts keep order and values through additions, deletions and growth."""


class A:
    pass


a = A()
for i in range(200):
    setattr(a, f"n{i}", i)
for i in range(0, 200, 3):
    delattr(a, f"n{i}")
print(sum(vars(a).values()), len(vars(a)), list(vars(a))[:5])
a.n0 = "again"
print(list(a.__dict__)[-1], a.n0, hasattr(a, "n3"), a.n199)
b = A()
b.x = 1
b.y = 2
del b.x
b.x = 3
print(vars(b), b.x, b.y)
b.__dict__["z"] = 4
print(b.z, vars(b))
b.__dict__ = {"q": 1}
print(b.q, hasattr(b, "x"))
del b.q
print(vars(b))


class Late:
    def __init__(self, log, name):
        self.log, self.name = log, name

    def __del__(self):
        self.log.append(self.name)


log = []
c = A()
c.one, c.two, c.three = Late(log, 1), Late(log, 2), Late(log, 3)
c.two = None
print(log)
del c
print(log)


class Key:
    def __init__(self, n):
        self.n = n

    def __hash__(self):
        return 7

    def __eq__(self, o):
        return self.n == o.n


for size in (1, 4, 7, 8, 9, 10, 11, 30):
    d = {}
    for i in range(size):
        d[Key(i)] = i
    for i in range(0, size, 2):
        del d[Key(i)]
    for i in range(size + 3):
        d[Key(i)] = -i
    print(size, [(k.n, v) for k, v in d.items()], len(d), Key(size) in d, Key(99) in d)
    e = dict(enumerate("abcdefghijklmnopqrstuvwxyz"[:size]))
    while len(e) > 1:
        e.popitem()
        first = next(iter(e))
        e[first + 100] = e.pop(first)
    print(e, e.get(3), -1 in e, 2**70 in e, None in e)

from collections import OrderedDict

for size in (3, 8, 9, 12):
    o = OrderedDict((i, i) for i in range(size))
    for i in range(size):
        o.move_to_end((i * 5) % size, last=i % 2 == 0)
    o.popitem(last=False)
    o["n"] = 1
    print(list(o), len(o), all(k in o for k in o))
d = {}
for i in range(50):         # a queue: one in, one out
    d[i] = i
    if i > 4:
        del d[i - 5]
print(d, 44 in d, 45 in d)
d = {i: i for i in range(8)}
try:
    for k in d:
        d[k + 100] = 1
except RuntimeError as e:
    print(e)
s = "h\u00e9llo w\u00f6rld" * 20
t = {s: 1, s[:5]: 2}
print(t[s[:5]], s[100], s.index("w", 60), getattr(A, "\u00e9", None), len(s))
setattr(A, "\u00e9", 5)
print(getattr(A, "\u00e9"), vars(A)["\u00e9"])
s += "\u00e9"
print(len(s), s[-1], s[150:160], hash(s) == hash("h\u00e9llo w\u00f6rld" * 20 + "\u00e9"))


class LRU(OrderedDict):     # reading an entry moves it while copy() walks the dict
    def __getitem__(self, k):
        v = super().__getitem__(k)
        self.move_to_end(k)
        return v


o = LRU((i, i) for i in range(5))
print(type(o.copy()).__name__)
d = {"stays": 0}
for i in range(100000):     # nothing piles up
    d[i] = i
    del d[i]
o = OrderedDict.fromkeys("abc")
for i in range(100000):
    o.move_to_end("abc"[i % 3], last=i % 2 == 0)
print(d, list(o))
