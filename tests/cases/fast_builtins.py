# Functions of random, binascii and str.split that have short ways in C++: their edges
import base64
import binascii
import random


def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = type(e).__name__, str(e)
    print(r)


class Bits(random.Random):
    def getrandbits(self, k): asked.append(k); return super().getrandbits(k)
class Fixed(random.Random):
    def random(self): return 0.25
class Both(Bits):
    def random(self): return 0.75
class Below(random.Random):
    def _randbelow(self, n): return n - 1
asked = []
for c in (random.Random, Bits, Fixed, Both, Below):
    r = c(3); print(c.__name__, [r.randint(1, 6) for _ in range(8)], r.randrange(2 ** 50), r.choice("abc"), r.random(), r.choice(range(50)), asked[:4], len(asked))
    x = [1, 2, 3, 4, 5]; r.shuffle(x); print(x, r.getrandbits(5), r.randbytes(3)); asked.clear()
r = random.Random(1); r.extra = 5; print(r.random(), r.extra); r.getrandbits = lambda k: 0; print(r.randint(4, 900))
show(r.random, 1); show(random.Random(1).getrandbits); show(random.Random(1).getrandbits, "a"); show(random.Random(1).getrandbits, -1); show(random.Random(1).getrandbits, True); show(random.Random(1).randint, 5, 4); show(random.Random(1).randint, 1.5, 4)
random.seed(9); print(random.random(), random.randint(1, 10 ** 6), random.getrandbits(40)); f = random.Random(2).random; print(f(), f())
for v in (b"", b"a", b"ab", b"abc", bytearray(b"xyz1"), memoryview(b"qq"), "str", 5, None): show(binascii.b2a_base64, v); show(base64.b64encode, v); show(binascii.b2a_base64, v, newline=False)
show(binascii.b2a_base64); show(binascii.b2a_base64, b"a", newline=0); show(binascii.b2a_base64, b"a", newline=[1]); show(binascii.b2a_base64, b"a", wrong=1); print(base64.b64encode(b"\xff\xfe", b"-_"), base64.urlsafe_b64encode(b"\xff\xfe\xfd"))
class B(bytes): pass
print(binascii.b2a_base64(B(b"sub")), type(b"a b".split()[0]), B(b"a,b").split(b","))
p = "a,b,,é,cd,".split(","); print(p, [len(x) for x in p]); print("a b  c".split(), "a b c".rsplit(None, 1), "a,b,c".rsplit(",", 1), "a,b,c".split(",", 1), "abc".split("b"), "".split(","), "".split(), "é€é".split("€"))
q = "x,y".split(","); d = {q[0]: 1, "x": 2}; q[0] += "1"; print(q, d, "x,y".split(",")); print(b"a,b".split(b","), bytearray(b"a,b").split(b","))
