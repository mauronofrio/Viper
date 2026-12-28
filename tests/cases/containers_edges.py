# Sorting, bytearrays, views, shifts and dictionary keys at their limits.
import random, math
from functools import cmp_to_key


class K:
    left = 0
    def __init__(self, v): self.v = v
    def __lt__(self, o):
        K.left -= 1
        if K.left == 0:
            raise ValueError("stop")
        return self.v < o.v


for n in (2, 5, 41, 64, 65, 300, 1000):
    for stop in (1, 3, n // 2, n, n * 3):
        for rev in (False, True):
            rnd = random.Random(n * stop)
            l = [K(rnd.randrange(n)) for _ in range(n)]
            ids = sorted(map(id, l)); K.left = stop
            try: l.sort(reverse=rev)
            except ValueError: pass
            K.left = 0
            assert len(l) == n and all(type(x) is K for x in l) and sorted(map(id, l)) == ids, (n, stop)
rnd = random.Random(5)
for n in (10, 100, 5000):
    for make in (lambda: rnd.random(), lambda: rnd.randrange(9), lambda: str(rnd.randrange(50)), lambda: (rnd.randrange(3), rnd.random()), lambda: rnd.choice([1, 2.5, True, 10**20])):
        l = [make() for _ in range(n)]
        for rev in (False, True):
            s = sorted(l, reverse=rev)
            assert all(a >= b if rev else a <= b for a, b in zip(s, s[1:]))
            p = sorted(range(n), key=l.__getitem__, reverse=rev)
            assert [l[i] for i in p] == s and all(l[a] != l[b] or a < b for a, b in zip(p, p[1:]))
l = list(range(200)); l.sort(key=cmp_to_key(lambda a, b: rnd.choice([-1, 1]))); print(sorted(l) == list(range(200)))
nan = float("nan"); print(sorted([3.0, nan, 1.0, 2.0, nan, 0.5]))
print(sorted(["é", "z", "a", "\U0001F600", "\uffff"]), sorted([(1, "b"), (1, "a"), (0,), ()]))

b = bytearray(range(20)); del b[:3]; del b[::4]; del b[-1]; b[1:3] = b"xyz"; b[::5] = b"\0" * len(b[::5]); b += b"end"; print(b)
b.insert(0, 7); print(b.pop(0), b.pop(), len(b)); del b[5:2]; print(len(b))
l = list(range(12)); del l[::-3]; del l[-1:]; l.insert(-100, "a"); l.insert(100, "z"); l.insert(2, l); print(l.pop(2) is l, l, l.pop(0), l.pop(-2))
try: b[::2] = b"1"
except ValueError as e: print(e)

d = {i: str(i) for i in range(10)}
print((3, "3") in d.items(), (3, "4") in d.items(), 3 in d.items(), (3,) in d.items(), d.keys() & {1, 2, 99}, d.keys() == set(range(10)), d.items() >= {(1, "1")}, d.keys() < {*range(11)})
big = {i << 40: i for i in range(3000)}; print(all(big[i << 40] == i for i in range(3000)), len({i / 7 for i in range(3000)}))

for x in (0, 1, -1, 2**63 - 1, -2**63, 2**63, 10**30, -10**30, -2**64, -2**96):
    print(x, [x << n for n in (0, 1, 2, 63)], [x >> n for n in (0, 1, 31, 32, 33, 64, 200)], x & 0xFFFFFFFFFF, x & -7)
for n in (100, 1300, 2600, 5000, 30000):
    a, c = rnd.getrandbits(n) | 1 << n, rnd.getrandbits(n * 2 // 3 + 1)
    p = a * c
    assert p == c * a and p // a == c and p % a == 0 and (a + 1) * c - p == c and pow(2, 61) % 7 == p * 0 + pow(2, 61, 7)
    assert int(hex(a), 16) == a and int(bin(a)[2:], 2) == a and int(oct(c), 0) == c and p % 97 == (a % 97) * (c % 97) % 97
    if n < 10000: assert int(str(a)) == a and str(-a)[1:] == str(a)
print(10**40, -10**27, 10**18, int("1_000" * 7), float(10**30 + 1), float(2**80 + 2**27 + 1))
print("  x\u2003".strip(), "ééabcé".strip("é"), "abc".startswith("b", 1), "abc".startswith(("x", "c"), None, 1), b"abc".endswith(b"b", 0, 2), "éab".startswith("a", 1), "abc".startswith("", 4))
print(float(" 1.5\n"), float("1_0.5"), float("-inf"), float("+3"), float(".5"), float("1e400"), f"{1e22:.2f} {2.675:.2f} {-0.0:.1f} {1e300:.0f}"[:60])
for bad in ("", "1__0", "+-1", "1\0", "0x1", "1e", "--1", "_1"):
    try: print("accepted", repr(bad), float(bad))
    except ValueError as e: print(e)
