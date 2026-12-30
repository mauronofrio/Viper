import json, random, time
r = random.Random(4); s = "".join(r.choice(["a", "è", "日", "😀", "\n", "b"]) for _ in range(1000))
u = list(s)
assert [s[i] for i in range(1000)] == u and [s[-i] for i in range(1, 1001)] == u[::-1]
for a in range(0, 1000, 37):
    for b in (a, a + 1, a + 63, a + 64, a + 65, 999, 1000, 2000):
        assert s[a:b] == "".join(u[a:b]), (a, b)
        for x in ("è", "日", "😀b", "zz", ""):
            i = s.find(x, a, b); t = "".join(u[a:b]); j = t.find(x)
            assert i == (j + a if j >= 0 else -1), (a, b, x, i, j)
            i = s.rfind(x, a, b); j = t.rfind(x)
            assert i == (j + a if j >= 0 else -1), (a, b, x, i, j)
print(len(s), s.index("日", 500) == u.index("日", 500), "è".find("", 1), "è".find("", 2), "abc".find("c", 0, 2), "abc".rfind("a", 1))
data = [{"id": i, "name": "perché %d" % i, "tags": ["x", "è"], "v": i / 4} for i in range(3000)]
t = time.perf_counter()
print(json.loads(json.dumps(data, ensure_ascii=False)) == data)
print(time.perf_counter() - t < 5)      # must not be quadratic
s = "è" * 100; s += "x"      # growing in place after the position index was built
print(s[99], s[100]); s += "日" * 5000; print(s[3000], s[-1], len(s), s.find("x"), s.rfind("è"), s[101:103])
def f():
    s = "è" * 100
    s += "x"
    a = s[99]
    for i in range(3):
        s += "日" * 5000
        print(s[3000 + i], s[-1], s[14000 if i > 1 else 70], len(s))
f()
