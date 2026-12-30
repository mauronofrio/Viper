"""bitarray: operators written in C, classes in Python that come from a type written in C."""
import copy
import io
import pickle

import bitarray
from bitarray import bitarray as B, frozenbitarray as F, decodetree, bits2bytes, get_default_endian
from bitarray import util as u


def show(f, *a, **k):
    try:
        print(f(*a, **k))
    except Exception as e:
        print(type(e).__name__, e)


a, b = B("1100101"), B("1010011", endian="little")
print(bitarray.__version__, a, repr(b), len(a), a.endian, b.endian, get_default_endian(), bits2bytes(9))
c = B("1010011")
print(a & c, a | c, a ^ c, ~a, a << 2, a >> 3, a + c, a * 2, 3 * a, a == c, a < c, a != c, 1 in a, B("00") in a, bool(B()), bool(a))
d = a.copy(); i = d; i &= c; i |= B("0000001"); i ^= c; i <<= 1; i >>= 2; i += c; i *= 2; print(d is i, d)
show(lambda: a & B("1")); show(lambda: a & 3); show(lambda: 3 & a); show(lambda: a << -1); show(lambda: a * "x"); show(lambda: a + 5); show(lambda: a[99]); show(lambda: B("12")); show(lambda: B(endian="x")); show(hash, a); show(lambda: a < 3); show(lambda: -a)
print(a[0], a[-1], a[1:4], a[::-1], a[[0, 2]], a[B("1000001")])
a[1:3] = B("0"); a[0] = 0; del a[-1]; a[::2] = 1; print(a); del a[1:3]; print(a, a.tolist(), a.to01(), a.tobytes(), a.count(), a.count(0), a.find(1), list(a.search(B("1"))))
a.append(1); a.extend([0, 1, True]); a.insert(0, 1); a.reverse(); a.invert(); a.fill(); a.append(1); a.sort(); a.append(0); print(a, a.pop(), a.index(1), a.all(), a.any(), a.buffer_info()[1:]); a.remove(1); a.clear(); print(a)
m = memoryview(B("0100000101000010")); print(m.tobytes(), m.readonly, m.format, len(m)); m[0] = 67; print(m[0], bytes(B("01000011")), bytearray(B("01000011")))
f = F("1100"); g = F("1100", "little"); h = F("0100"); print(repr(f), hash(f) == hash(g), f == g, {f: 1}[g], isinstance(f, B), F.__mro__, type(f & h), type(f + f), type(f[1:]), type(~f), type(f.copy()), type(copy.deepcopy(f)))
show(f.append, 1); show(lambda: f.__setitem__(0, 1)); show(f.sort); show(lambda: memoryview(f).__setitem__(0, 1))


class Mine(B):
    kind, name = "mine", "none"

    def __new__(cls, *a, name="x", **k):
        o = super().__new__(cls, *a, **k); o.name = name; return o

    def __init__(self, *a, name=None, **k): self.seen = len(self)
    def __repr__(self): return f"<{self.name} {self.to01()} {super().__repr__()}>"
    def __and__(self, o): return "and", super().__and__(o)
    @property
    def ones(self): return self.count(1)


x = Mine("1101", name="n"); x.more = [1]; y = x; keep = [x]; print(x, x.kind, x.ones, x.seen, x.__dict__, x & B("1000"), B("1000") & x, type(x).__name__, isinstance(x, Mine), y is keep[0]); x.append(1); print(x, len(x)); x.extend(x); print(x)
del x, y; print(keep[0].more, keep.pop().name)
print(copy.copy(Mine("11")).to01(), pickle.loads(pickle.dumps(B("10110", "little"))), pickle.loads(pickle.dumps(F("111"))))
s = {"a": B("0"), "b": B("10"), "c": B("11")}; e = B(); e.encode(s, "abcab"); print(e, list(e.decode(s)), "".join(e.decode(decodetree(s))), decodetree(s).nodes(), decodetree(s).todict() == s); show(lambda: list(B("1").decode(s)))
z = B(); z.frombytes(b"AB"); o = io.BytesIO(); z.tofile(o); o.seek(0); w = B(); w.fromfile(o); print(z, w == z, z.unpack(), z.bytereverse(), z)
print(u.zeros(5), u.ones(3), u.ba2hex(B("10101111")), u.hex2ba("f0"), u.ba2int(B("1011")), u.int2ba(10, 6), u.count_and(B("110"), B("011")), u.parity(B("111")), u.serialize(B("101")), u.deserialize(b"\x05\xa0"), u.huffman_code({"a": 5, "b": 2, "c": 1}), u.ba2base(32, B("1010101010")), u.sc_decode(u.sc_encode(B("1000100"))), u.vl_decode(u.vl_encode(B("1011"))), u.strip(B("00100"), "both"), u.pprint(B("1" * 20)))
show(u.ba2int, B()); show(u.hex2ba, "zz"); show(u.ba2int, 5)
for t in (B, F, decodetree): print(t, t.__name__, t.__module__, t.__doc__.splitlines()[0])


print(B("1011").__reduce_ex__(4))
print(B("1011").__reduce__())
print(pickle.loads(pickle.dumps(B("10110", "little"))))
print(pickle.loads(pickle.dumps(F("111"))))
class M(B): pass
m = M("11"); m.x = 3; print(m.__reduce__())
print(copy.copy(m))
c = pickle.loads(pickle.dumps(m)); print(c, c.x)
