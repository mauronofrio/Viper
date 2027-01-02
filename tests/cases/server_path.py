"""What the code of a web server does all the time: text in ASCII and not, numbers with zeros, unpacking, struct_time, headers as bytes."""
import collections, os, time


def tried(f, *a):
    try: return f(*a)
    except Exception as e: return type(e).__name__, str(e)


class It:
    def __init__(self, n): self.n, self.calls = n, []
    def __iter__(self): self.calls.append("iter"); return self
    def __next__(self):
        self.calls.append("next"); self.n -= 1
        if self.n < 0: raise StopIteration
        return self.n
class Bad:
    def __iter__(self): raise TypeError("of its own")
class NotIter:
    def __iter__(self): return 5
class NoIter: __iter__ = None
class Seq:
    def __getitem__(self, i):
        if i > 1: raise IndexError
        return i * 10
class Tup(tuple):
    def __iter__(self): return iter(("own", "iter"))
class TupNext(tuple): pass
class Meta(type):
    def __iter__(c): return iter((c.__name__, 2))
class Cls(metaclass=Meta): pass
class Li(list): pass


def two(x): a, b = x; return a, b
def star(x): a, *b, c = x; return a, b, c


P = collections.namedtuple("P", "x y"); Q = collections.namedtuple("Q", "x y z")
for make in (lambda: It(1), lambda: It(2), lambda: It(3)):
    o = make(); print(tried(two, o), o.calls); o = make(); print(tried(star, o), o.calls)
for v in (Bad(), NotIter(), NoIter(), Seq(), Tup((1, 2)), TupNext((1, 2)), TupNext((1,)), TupNext((1, 2, 3)), P(1, 2), Q(1, 2, 3), Cls, NoIter, 5, None, "ab", "abc", b"ab", {1: 2, 3: 4}, [1, 2], [1], [1, 2, 3], Li([1, 2]), Li([1]), range(2), range(3), (x for x in "ab"), {7}, It): print(tried(two, v), tried(star, v) if not hasattr(v, "send") else "")
p = P(1, 2); P.__iter__ = lambda self: iter("zw"); print(two(p)); del P.__iter__; print(two(p))

# struct_time
t = time.gmtime(86400 * 365.25 * 30 + 3661); y, mo, d, h, mi, s, wd, yd, dst = t; print(y, mo, d, h, mi, s, wd, yd, dst, t, t.tm_zone, t.tm_gmtoff, len(t), t[:3], t[-1], t == tuple(t), hash(t) == hash(tuple(t)), type(t), time.gmtime(0) < t)
print(tried(two, t), t.n_fields, t.n_sequence_fields, t.__reduce__()[1][0], time.struct_time(range(9)), time.struct_time(range(11)).tm_zone, tried(setattr, t, "tm_year", 5)[0], time.strftime("%Y-%m-%d %H:%M:%S", t), time.mktime(time.localtime(1e9)), [*t][0], t + (1,), isinstance(t, tuple), tried(lambda: t.tm_none)[0])
print(tried(time.gmtime, 1e30)[0], tried(time.gmtime, "x"), time.gmtime(1.9).tm_sec, os.stat(".").st_mode == os.stat(".")[0], len(os.stat(".")))

# % with zeros
for f, a in (("%02d", 5), ("%02d", 55), ("%02d", 555), ("%02d", -5), ("%03d", -5), ("%04d:%02d", (5, -12)), ("%s, %02d %3s %4d %02d:%02d:%02d GMT", ("Mon", 3, "Jan", 1970, 1, 2, 3)), ("%09d", 1), ("%3s|%3s|%3s", ("à", "ß€", "long")), ("%3d|%3d", (-5, 12345)), ("%3s", 5), ("%03s", 5), ("%3", 5), ("%3%", ()), ("%12s", "a"), ("%5d%%%2s", (1, "b")), ("%3", ()), ("%00d", 1), ("%010d", 1), ("%02s", "a"), ("%02d", "a"), ("%02d", True), ("%02d", 1 << 70), ("%0d", 7), ("%02", 7), ("%0", 7), ("%01d", 0), ("%02i", 7), ("%02x", 255), ("%2d", 7), ("%02d%02d", 7), ("%02d", (1, 2)), ("%02.3d", 7), ("%02d", 7.9), ("%020d", 9223372036854775807), ("%05d", -9223372036854775808)):
    print(repr(f), repr(tried(lambda: f % a)))

# Cases, codecs, bytes
for w in ("content", "CONTENT", "cONTENT-type", "", "a", "A", "1a", "éCOLE", "ǆA", "ßA", "aΣ", "x\0Y", "aÉ", "İX", "ŉ", "a" * 40 + "B"): print(repr(w.capitalize()), w.title(), w.upper(), w.lower(), ascii(w.encode("utf-8").capitalize()), w.isascii())
class St(str): pass
print(St("aB").capitalize(), type(St("aB").capitalize()), type(St("Ab").capitalize()), tried(lambda: "a".capitalize(1)), str.capitalize("xY"), tried(str.capitalize, 5)[0])
for b in (b"Host: a\r\nX-Y:  b \r\n", bytearray(b"Host: a\r\nX-Y:  b \r\n")):
    print(b.find(b"\r\n"), b.split(b"\r\n"), b.strip(), b.upper(), b.lower(), b.replace(b"-", b"_").decode("latin-1"), b.startswith((b"H", b"x")), b.rstrip(b"\r\n"), b.partition(b":"), b.count(b"a"), b.index(b"X"), tried(b.index, b"zz"), tried(lambda: b.append(1)), tried(lambda: b.nope), hasattr(b, "extend"), tried(lambda: b.decode("ascii", "x", 1)), tried(lambda: b.find()), b.hex(" ")[:8], tried(lambda: b.split(sep=b":", maxsplit=1)), tried(lambda: b.upper(x=1)))
class By(bytes):
    def find(self, *a): return "own"
print(By(b"ab").find(b"b"), By(b"ab").upper(), type(By(b"ab").upper()), bytes.find(b"ab", b"b"), b"\xff\xfe".decode("latin-1"), tried(b"\xff".decode))
