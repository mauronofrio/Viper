import random, secrets


def show(name, f, *a, **k):
    try:
        r = f(*a, **k)
    except Exception as e:
        r = type(e).__name__
    print(name, "->", r)


r = random.Random(7)
print(r.randrange(10 ** 30), r.randrange(0, 2 ** 100, 2 ** 70), r.randint(-2 ** 80, 2 ** 80), r.randint(0, 2 ** 64), r.randrange(5, -5, -3), r.randrange(True, 4))
print(max(r.randint(0, 2 ** 200) for _ in range(20)).bit_length() > 190)
for a in ((0,), (5, 5), (5, 1), (1, 5, -1), (1, 5, 0), (1.5,), (1, 2.5), ("a",), (3, None, 2)): show(f"randrange{a}", r.randrange, *a)
show("sample", r.sample, range(10 ** 12), 3); show("sample huge", r.sample, range(10 ** 18), 3)
show("counts", r.sample, ["a", "b", "c"], 5, counts=[3, 1, 4]); show("counts", r.sample, [1, 2], k=2, counts=[1]); show("counts", r.sample, [1, 2], k=2, counts=[1, -1]); show("counts", r.sample, [1, 2], k=9, counts=[1, 1]); show("counts", r.sample, [1, 2], k=0, counts=[0, 0])
show("set", r.sample, {1, 2, 3}, 2); show("dict", r.sample, {1: 2}, 1); show("big", r.sample, [1, 2], 3); show("neg", r.sample, [1, 2], -1); show("str", r.sample, "abcdef", 3)
show("w1", r.choices, "abc", [1, 2]); show("w2", r.choices, "abc", [0, 0, 0]); show("w3", r.choices, "abc", [1, 2, 3], cum_weights=[1, 2, 3]); show("w4", r.choices, "abc", 5); show("w5", r.choices, "abc", [float("inf"), 1, 1]); show("w6", r.choices, "abc", [1, 5, 1], k=4); show("w7", r.choices, "abc", cum_weights=[1, 5, 6], k=4); show("w8", r.choices, [], k=2)
show("choice", r.choice, []); show("choice", r.choice, "xyz"); show("choice", r.choice, range(10 ** 15))
for n, p in ((10, 0.5), (0, 0.5), (5, 0.0), (5, 1.0), (1, 0.3), (1000, 0.3), (1000, 0.9), (40, 0.01)): show(f"binomial {n} {p}", r.binomialvariate, n, p)
show("binomial", r.binomialvariate, -1, 0.5); show("binomial", r.binomialvariate, 5, 1.5); show("binomial", r.binomialvariate)
show("bits", r.getrandbits, -1); show("bits", r.getrandbits, 0); show("bits", r.getrandbits, 100); show("bytes", r.randbytes, 5)
for n, a in (("uniform", (1, 2)), ("triangular", ()), ("triangular", (0, 1, 0.2)), ("betavariate", (1, 2)), ("expovariate", ()), ("expovariate", (2,)), ("gammavariate", (0.5, 1)), ("gammavariate", (3, 1)), ("gauss", ()), ("normalvariate", ()), ("lognormvariate", ()), ("vonmisesvariate", (0, 4)), ("paretovariate", (3,)), ("weibullvariate", (1, 2))): show(n, getattr(r, n), *a)
show("gamma", r.gammavariate, 0, 1)
for s in (5, -5, "text", b"bytes", bytearray(b"ba"), 1.5, 2 ** 100): print(random.Random(s).random())
show("seed", random.Random, (1, 2)); show("seed", random.Random, [1])
r.seed("a", version=1); print(r.random())
print(0 <= secrets.randbelow(5) < 5, secrets.randbits(300).bit_length() <= 300, secrets.choice([4]), len(secrets.token_hex(5)), len(secrets.token_bytes(7)), secrets.compare_digest("a", "a"))
show("below", secrets.randbelow, 0); show("below", secrets.randbelow, -1); show("urlsafe", lambda: len(secrets.token_urlsafe(8)))
print(max(secrets.randbelow(2 ** 200) for _ in range(20)).bit_length() > 190)
s = random.SystemRandom(); print(0 <= s.random() < 1, s.randint(3, 3), len(s.sample(range(9), 4)), max(s.randrange(2 ** 150) for _ in range(20)).bit_length() > 140)
show("state", s.getstate); show("state", r.setstate, (1, 2)); st = r.getstate(); x = r.random(); r.setstate(st); print(x == r.random(), len(st), st[0], len(st[1]))
