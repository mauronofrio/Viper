# memoryview with every format, several dimensions, and arrays that share their memory.
import array
import struct


def tell(f, *a, **k):
    try:
        print(f(*a, **k))
    except Exception as e:
        print(type(e).__name__, e)


a = array.array("i", [1, 2, 3, 4])
m = memoryview(a)
print(m.format, m.itemsize, m.nbytes, m.shape, m.strides, m.ndim, len(m), m.readonly, m.obj is a, m.tolist(), m[1], m[-1])
m[1] = 77
print(a)
struct.pack_into("<i", m.cast("B"), 8, -5)
print(a, list(m), 77 in m, m[1:3].tolist(), m[::-1].tolist(), m[::2].strides)
m[:2] = array.array("i", [8, 9])
print(a)
tell(m.__setitem__, slice(0, 2), b"12345678")
tell(m.__setitem__, slice(0, 2), array.array("i", [1]))
tell(m.__setitem__, 0, "x")
tell(m.__setitem__, 0, 2 ** 40)
tell(m.__getitem__, 9)
tell(a.append, 1)
tell(a.pop)
tell(m.cast, "h")
tell(m[::2].cast, "B")
m.release()
tell(m.tolist)
a.append(5)
print(a)

b = bytearray(range(24))
m = memoryview(b)
for f in ("b", "B", "h", "H", "i", "I", "q", "Q", "f", "d", "?", "c", "@h", "@B"):
    try:
        c = m.cast(f)
        print(f, c.format, c.itemsize, c.shape, c.tolist()[:3])
    except Exception as e:
        print(f, type(e).__name__, e)
for f in ("<i", "x", "ii", "", 5):
    tell(m.cast, f)
c = m.cast("B", (2, 3, 4))
print(c.shape, c.strides, c.ndim, len(c), c.tolist(), c[1, 2, 3], c.nbytes, c.c_contiguous)
c[0, 0, 1] = 200
print(b[1], c.tobytes() == bytes(b), c == m.cast("B", [2, 3, 4]), c == m)
tell(c.__getitem__, 0)
tell(c.__getitem__, (0, 0))
tell(c.__getitem__, (0, 0, 9))
print(c[0:1].shape, c[1:].tolist())
tell(m.cast, "B", (5, 5))
tell(m.cast, "h", (0, 1))
tell(list, c)
d = m.cast("d", (3, 1))
print(d.shape, d.strides, d.cast("B").shape)
z = memoryview(b"abcd").cast("i", shape=[1])
print(z.tolist(), z.readonly)
tell(b.append, 1)
tell(b.extend, b"12")
tell(b.clear)
tell(b.pop)
tell(b.__delitem__, 0)
b[0:2] = b"zz"
b[0] = 1
print(len(b))
del m, c, d
b.append(1)
print(len(b))

print(memoryview(b"abc") == b"abc", memoryview(b"abc") == bytearray(b"abd"), memoryview(b"abc") == "abc", memoryview(b"abc") != 3)
print(memoryview(array.array("i", [1, 2])) == array.array("q", [1, 2]), memoryview(array.array("i", [1])) == memoryview(array.array("d", [1.0])))
tell(lambda: memoryview(b"a") < memoryview(b"b"))
print(hash(memoryview(b"abc")) == hash(b"abc"))
tell(hash, memoryview(bytearray(b"abc")))
tell(hash, memoryview(array.array("i", [1])).toreadonly())
print(memoryview(b"abcd").hex(), memoryview(b"abcd").hex(":"), memoryview(b"abcd").hex("-", 2), memoryview(b"abcdef")[::2].hex())
print(memoryview(b"abcdef")[::2].contiguous, memoryview(b"abcdef")[::2].tobytes(), bytes(memoryview(b"abcdef")[::-1]))
print(memoryview(b"ab").tobytes("C"), memoryview(b"ab").tobytes(order=None))
tell(memoryview(b"ab").tobytes, "X")
tell(memoryview, 5)
tell(memoryview, "x")
tell(memoryview)
print(memoryview(object=b"q").tolist())
with memoryview(b"xyz") as w:
    print(w[0])
print(repr(w)[:19], repr(memoryview(b''))[:12])
tell(w.__enter__)
tell(len, w)
x = memoryview(b"x").cast("c")
print(x[0], x.tolist(), b"x" in x)
tell(x.__setitem__, 0, b"y")
y = memoryview(bytearray(4)).cast("c")
tell(y.__setitem__, 0, b"yy")
tell(y.__setitem__, 0, 5)
y[0] = b"k"
print(y.tobytes())
q = memoryview(bytearray(4)).cast("?")
q[1] = 5
print(q.tolist())
f = memoryview(bytearray(4)).cast("f")
f[0] = 1.5
print(f[0], f.tobytes())
tell(f.__setitem__, 0, "a")
tell(f.__delitem__, 0)

a = array.array("H", [1, 2, 3])
import io
n = io.BytesIO(b"\x05\x00\x06\x00\x07\x00").readinto(a)
print(n, a)
print(memoryview(memoryview(a)).obj is a, bytes(a), bytearray(a)[:2])
import collections.abc
print(isinstance(memoryview(b""), collections.abc.Sequence), reversed(memoryview(b"ab")).__class__.__name__, list(reversed(memoryview(b"ab"))))
