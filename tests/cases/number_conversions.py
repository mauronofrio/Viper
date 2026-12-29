# Numbers out of objects, their texts and hashes, ranges and slices with odd arguments, comparisons.
import warnings, array, pickle, sys
def t(f, *a, **k):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try: r = f(*a, **k); print(type(r).__name__, repr(r), end="")
        except Exception as e: print(type(e).__name__, e, end="")
    print("", *[(x.category.__name__, str(x.message)) for x in w])
print([format(v, ".4") for v in (123.456, 1234.56, 12345.6, 1e5, 0.00001234, 1000.0, 9999.9)], [format(v, ".1") for v in (0.0, 5.0, 12.0, 0.1)], format(123456.0, ".3"), format(1234.5, "10.2"))
class FI(float): pass
class A(float):
    def __float__(self): return 42.0
class B(float):
    def __float__(self): return FI(43.0)
class C:
    def __float__(self): return FI(44.0)
class D:
    def __float__(self): return "x"
class E:
    def __index__(self): return 7
class F(int):
    def __int__(self): return 42
class G:
    def __int__(self): return True
class H:
    def __index__(self): return True
class I:
    def __trunc__(self): return 5
class J(int):
    def __index__(self): return 42
class K:
    def __int__(self): return 1.5
for x in (A(5), B(5), C(), D(), E(), F(7), G(), H(), J(7), K(), FI(2.5)): t(float, x); t(int, x)
t(int, I()); t(lambda: hex(H())); t(lambda: [1, 2, 3][H()]); t(int, x=1); t(int, "11", base=2); t(int, base=2); t(float, x=1); t(complex, real=1, imag=2)
for x in (array.array("B", b"42"), memoryview(b"42"), bytearray(b"42"), b" 42 ", array.array("u", "42") if sys.platform == "win32" else b"1"): t(int, x); t(float, x)
n = float("nan"); print(n in {n}, hash(n) == hash(n))
for a in ((1.7976931348623157e308, -308), (1.6e308, -308), (-1.7e308, -308), (5e-324, 324), (1.5, -400), (1.5, 400)): t(round, *a)
c = 4.25 + 1.5j; print(complex(c) is c); 
for s in ("1+2j", " ( 1+2j ) ", "1_0+2_0j", "1e3j", "+j", "-j", "1-j", "(1+2j", "1+2", "1+1j ", "1j+1", "\u06f1+2j", "nan", "-inf+nanj", "1__0", "\N{EM SPACE}(3+4j)\N{EN SPACE}", "1 + 2j", "", "j1", "1e", "1+-2j"): t(complex, s)
print("%#027x" % 1375488932362216742658885, "%#+010x" % 255, "%#010o" % 8, "%-#10xz" % 255, "%# x" % 255, "%#.5x" % 255, "%+.5d" % 42, "% 05d" % 42, "%08.3d" % 5, "%#X" % 255, "%010s|" % "a")
for f, v in ((b"%c", 256), (b"%c", b"ab"), (b"%c", "a"), (b"%s", "a"), (b"%b", 5), (b"%a", "é"), (b"%x", 1.5), (b"%d", "1"), (b"%c", -1)): t(lambda: f % v)
print(f"{-0.0:z}", f"{-0.0 - 0j:z}", f"{-1e-9:z.1f}", f"{complex(-0.0, -0.0):z.1f}", f"{complex(-1e-9, -5):z.2e}")
for r in (range(2**63 - 2, 2**63 - 1, 2), range(-2**63 + 1, -2**63, -2), range(1, 2, 2**63 - 1), range(-1, -2, -2**63), range(5), range(2**70, 2**70 + 3), range(0)):
    i = iter(r); print(list(pickle.loads(pickle.dumps(i))), i.__reduce__()[1:], end=" "); next(i, 0); print(i.__reduce__()[1:], list(pickle.loads(pickle.dumps(i))), i.__length_hint__())
i = iter(range(10)); i.__setstate__(3); print(next(i)); i.__setstate__(-5); print(next(i)); i.__setstate__(50); print(list(i))
for s, n in ((slice(None), -1), (slice(None), 2**100), (slice(None, None, 0), 5), (slice(1, 2**100, 2**90), 2**99), (slice("a"), 5), (slice(E(), None), 100), (slice(None, None, -1), 0)): t(s.indices, n)
class V:
    def __init__(s, x): s.x = x
    def __iter__(s): return iter(s.x)
class W:
    def __bytes__(s): return b"\1\2"
for x in (V([1, 2]), W(), [255, 1], "ab", 5, V([300])): t(int.from_bytes, x)
log = []
class L:
    def __eq__(s, o): log.append("L.eq"); return NotImplemented
class R:
    def __eq__(s, o): log.append("R.eq"); return NotImplemented
    def __ne__(s, o): log.append("R.ne"); return NotImplemented
class Base:
    def __eq__(s, o): log.append("Base.eq"); return NotImplemented
class Der(Base):
    def __eq__(s, o): log.append("Der.eq"); return NotImplemented
    def __ne__(s, o): log.append("Der.ne"); return NotImplemented
for a, b in ((L(), R()), (R(), L()), (Base(), Der()), (Der(), Base())):
    for o in ("==", "!="): log.clear(); r = a == b if o == "==" else a != b; print(o, r, log)
