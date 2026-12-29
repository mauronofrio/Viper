# The arguments of functions of the modules written in C: how many, of which type, and what the unusual ones do.
import binascii, bisect, cmath, collections, decimal, functools, hashlib, heapq, hmac, itertools, math, operator, struct, unicodedata, zlib


class Idx:
    def __index__(self): return 1


def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = f"{type(e).__name__}: {e}"
    print(getattr(f, "__name__", f), str(a)[:60].split(" at 0x")[0], k or "", "->", repr(r))


print(str(b"a"), str(*[b"a"]), list(map(str, [b"a", 1])), [f(b"a") for f in (str, repr)])
nan, inf, big = float("nan"), float("inf"), 10**30
for name, args in [("atan2", (1,)), ("atan2", (1, 2, 3)), ("sqrt", ()), ("sqrt", (1, 2)), ("isnan", (1, 2)), ("factorial", (1, 2)), ("comb", (1,)), ("comb", (5, 2, 1)), ("comb", (big, 2)), ("comb", (5, big)), ("comb", (-1, 2)), ("comb", (5, -1)),
                   ("perm", (5, None)), ("perm", (-1,)), ("perm", (5, -1)), ("perm", (big, 2)), ("perm", (-1, 0)), ("perm", ()), ("gcd", (1.5,)), ("gcd", (12, 18, 27)), ("gcd", ()), ("gcd", (-big, 10**20)), ("lcm", (0, 1j)), ("lcm", (4, -6)), ("lcm", ()),
                   ("remainder", (0, 0)), ("remainder", (5, 3)), ("remainder", (inf, 1)), ("remainder", (1, inf)), ("remainder", (nan, 0)), ("ldexp", (1.5, Idx())), ("ldexp", (1.5, 2)), ("trunc", (Idx(),)), ("trunc", (2.7,)), ("fsum", ([1], 2)),
                   ("dist", ([1], [2], 3)), ("copysign", (1,)), ("pow", (1,)), ("hypot", ("a",)), ("fmod", (1,)), ("modf", (1, 2)), ("frexp", ()), ("ulp", (1, 2)), ("nextafter", (1,)), ("isclose", (1,)), ("prod", ()), ("prod", ([2, 3], 4)), ("sumprod", ([1], [2], 3)), ("isqrt", (4, 5)), ("exp", (1, 2)), ("floor", (1, 2))]:
    show(getattr(math, name), *args)
show(math.sqrt, x=1); show(math.isclose, 1, 1.1, rel_tol=0.5); show(math.prod, [2], start=5); show(math.atan2, y=1, x=2)
show(cmath.sqrt, "1"); show(cmath.exp, None); show(cmath.log, 1, 1); show(cmath.log, 0, 2); show(cmath.log, 0); show(cmath.rect, 1, "2"); show(cmath.isclose, 1, "1"); show(cmath.phase, -1); show(cmath.polar, "1"); show(cmath.polar, 1); show(cmath.log, 1, None); show(cmath.log, 8, 2)
show(operator.length_hint, 0, Idx()); show(operator.length_hint, 0, True); show(operator.length_hint, 0, big)
for f in (bisect.bisect, bisect.bisect_left): show(f, {1: 2}, 0); show(f, {1}, 0); show(f, 5, 0); show(f, [1, 2], 1, -1); show(f, [1, 2], 1, Idx()); show(f, [1, 2], 1, 0, big)
for f in (bisect.insort, bisect.insort_left): show(f, 0, 0); show(f, "ab", 0); show(f, {1: 2}, 0)
for f, a in ((heapq.heapify, ({1},)), (heapq.heappush, (0, 0)), (heapq.heappush, (collections.deque([1]), 0)), (heapq.heappop, ({1},)), (heapq.heappop, ([],)), (heapq.heappushpop, ({1: 2}, 0)), (heapq.heapreplace, ((1,), 0)), (heapq.heapreplace, ([], 0))): show(f, *a)
print(list(itertools.islice(itertools.count(True), 3)), list(enumerate("ab", Idx()))); show(enumerate, [], []); show(enumerate, "a", 1.5); show(functools.cache, 0); show(itertools.count, "a")
view = memoryview(b"abcd")[::2]
for f in (binascii.a2b_hex, binascii.b2a_hex, binascii.b2a_base64, binascii.crc32, zlib.adler32, zlib.crc32, zlib.compress, lambda v: hashlib.md5(v), lambda v: hashlib.sha256(v)): show(f, view)
show(hmac.compare_digest, b"a", view); show(binascii.crc32, b"a", Idx()); show(binascii.crc32, b"a", ""); show(zlib.adler32, b"a", Idx()); show(binascii.hexlify, b"ab", None); show(binascii.hexlify, b"ab", "-", None); show(zlib.decompress, 0, 1)
for f in (unicodedata.category, unicodedata.name, unicodedata.decimal, unicodedata.normalize): show(f, b"a")
show(unicodedata.normalize, "", ""); show(unicodedata.normalize, "", "é"); show(unicodedata.normalize, "NFC", b"a"); show(unicodedata.digit, "ab")
show(struct.unpack_from, "2s", b"abc", Idx()); show(struct.pack, "i", None); show(struct.unpack, "i", b"")
for t in (bytes, bytearray): show(t, Idx()); show(t, 0, 0); show(t, 5, "ab"); show(t, [], "ab"); show(t, "a", "ascii", None); show(t, "a"); show(t, -1); show(t, 1.5)
show(int, 0, 1); show(int, 5, 10); show(str, b"a", None); show(str, "a", "ascii"); show(sum, [], b"a"); show(sum, [], bytearray()); show(sum, [1], ""); show(chr, big); show(chr, -1); show(all); show(any, 1, 2); show(hash, 1, 2); show(bin); show(format); show(complex, 1, [])
print(sorted(vars())[:2] == sorted(globals())[:2], (lambda q: vars())(3))
