"""struct: every way in, with right and wrong arguments."""
import array
import struct


def t(f, *a, **k):
    try:
        print(repr(f(*a, **k)))
    except Exception as e:
        print(type(e).__name__, e)


class Index:
    def __index__(self):
        return 7


class Text(str):
    pass


class Data(bytes):
    pass


for fmt, args in (("<IHB", (1, 2, 3)), (">Qd", (2**64 - 1, 1.5)), ("=5s3p?", (b"ab", b"xyz", True)), ("<bBhH", (-128, 255, -5, 65535)), ("3x", ()), ("", ()),
                  ("<e f", (0.5, 2.25)), ("!qQ", (-2**63, 2**63)), ("c2c", (b"a", b"b", b"c")), (b"<I", (9,)), (Text("<H"), (3,)), ("@bi", (1, 2)), ("0i2H", (1, 2))):
    p = struct.pack(fmt, *args)
    print(fmt, p, struct.unpack(fmt, p), struct.calcsize(fmt), struct.unpack_from(fmt, b"zz" + p, 2), list(struct.iter_unpack(fmt, p * 2)) if p else None)
    s = struct.Struct(fmt)
    print(s.format, s.size, s.pack(*args) == p, s.unpack(p), s.unpack_from(b"z" + p + b"z", offset=1), s.unpack(bytearray(p)), s.unpack(memoryview(p)), s.unpack(Data(p)))
t(struct.pack, "<I", -1); t(struct.pack, "<I", 2**32); t(struct.pack, "<B", 256); t(struct.pack, "<b", -129); t(struct.pack, "<q", 2**63); t(struct.pack, "<Q", -1)
t(struct.pack, "<I", 1.5); t(struct.pack, "<I", "a"); t(struct.pack, "<I", Index()); t(struct.pack, "<d", "a"); t(struct.pack, "<d", 3); t(struct.pack, "<d", Index()); t(struct.pack, "<f", 1e300)
t(struct.pack, "<I"); t(struct.pack, "<I", 1, 2); t(struct.pack); t(struct.pack, "<Z", 1); t(struct.pack, 5, 1); t(struct.pack, None); t(struct.pack, "<s", "a"); t(struct.pack, "<c", b"ab")
t(struct.pack, "<?", 5); t(struct.pack, "<?", []); t(struct.pack, "<I", True); t(struct.pack, "<4s", bytearray(b"ab")); t(struct.pack, "<4s", b"abcdef")
t(struct.unpack, "<I", b"abc"); t(struct.unpack, "<I", "abcd"); t(struct.unpack, "<I", array.array("B", b"abcd")); t(struct.unpack, "<I", None); t(struct.unpack, "<I"); t(struct.unpack, "I2", b"")
t(struct.unpack_from, "<I", b"abcdef", 2); t(struct.unpack_from, "<I", b"abcdef", -4); t(struct.unpack_from, "<I", b"abcdef", 3); t(struct.unpack_from, "<I", b"abcdef", -9)
t(struct.unpack_from, "<I", b"abcdef", offset=1); t(struct.unpack_from, "<I", buffer=b"abcdef", offset=1); t(struct.unpack_from, "<H", b"abc", True); t(struct.unpack_from, "<H", b"abc", -1)
t(struct.calcsize, "<IHB"); t(struct.calcsize, "IHBQ"); t(struct.calcsize, "z"); t(struct.calcsize, 3); t(struct.calcsize, b"<I"); t(struct.calcsize, " < I"); t(struct.calcsize, "2 I")
b = bytearray(8)
struct.pack_into("<HH", b, 2, 1, 2); print(b); t(struct.pack_into, "<I", b, 6, 1); t(struct.pack_into, "<I", b"abcd", 0, 1)
t(struct.Struct, "<Z"); t(struct.Struct, 5); s = struct.Struct("<HH"); t(s.pack, 1); t(s.pack, 1, 70000); t(s.unpack, b"abc"); t(s.unpack_from, b"abc"); t(s.pack_into, b, 0, 5, 6); print(b)


class Header(struct.Struct):
    def __init__(self):
        super().__init__("<HB")
        self.note = "n"

    def unpack(self, data):
        return dict(zip("ab", super().unpack(data)))


h = Header()
print(h.unpack(h.pack(1, 2)), h.size, h.format, h.note)
f = struct.Struct("<I").pack
print(list(map(f, [1, 2])), list(map(struct.Struct("<I").unpack, [b"abcd"])))
for i in range(150):        # more formats than are kept
    assert struct.unpack(f"<{i}sB", bytes(i) + b"\1") == (bytes(i), 1)
print(struct.unpack("<IHB", bytes(range(7))))
