# Searches for long texts that nearly match everywhere take a time that grows with the length, not with its square.
import doctest, random, inspect, builtins
for mk in (str, lambda x: x.encode(), lambda x: bytearray(x.encode())):
    for n in (1000, 1_000_000):
        a, b = "a" * n, "b" * n
        hay, needle = mk(a + a + b + a + a), mk(a + b + b + a)
        print(hay.find(needle), hay.count(needle), needle in hay, (hay + needle).find(needle), (hay + needle).count(needle), len((hay + needle + needle).split(needle)), len((hay + needle).replace(needle, mk("x"))), len((hay + needle).partition(needle)[0]))
    n = 30_000
    needle, hay = mk("ab" * n), mk(("ab" * (n - 1) + "b") * 2)
    print(hay.find(needle), hay.count(needle), (hay + needle).find(needle), (hay + needle).count(needle), (hay + needle).index(needle, 5))
r = random.Random(5)
for i in range(3000):
    s = "".join(r.choice("ab" if i % 2 else "abé") for _ in range(r.randrange(400)))
    d = s[r.randrange(len(s) + 1):][:r.randrange(30, 90)] if i % 3 else "".join(r.choice("ab") for _ in range(r.randrange(33, 36)))
    slow = next((k for k in range(len(s) - len(d) + 1) if s[k:k + len(d)] == d), -1)
    if s.find(d) != slow or s.encode().find(d.encode()) != (-1 if slow < 0 else len(s[:slow].encode())):
        print("wrong", s, d)
hard = "a" * 6000
print((hard + "b" + hard).find("a" * 5999 + "ba"), (hard * 3 + "é").find("a" * 7000 + "é"))
print(type(doctest.DocTestSuite(builtins)).__name__)
for f in (inspect.getsourcefile, inspect.getfile):
    try: f(builtins)
    except TypeError as e: print(e)
