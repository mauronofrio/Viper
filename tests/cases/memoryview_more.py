# reversed() over items, released views, tuples and slices as indices, hashes that stay, cycles through a view.
import array, gc, weakref


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:110])
    except Exception as e: print(type(e).__name__, e)


a = array.array("i", [97, -98, 99]); m = memoryview(a)
print(list(reversed(m)), list(reversed(m[::2])), list(reversed(memoryview(b"abc"))), list(reversed(memoryview(bytearray(b"abc"))[1:])), list(reversed(memoryview(array.array("d", [1.5, 2.5])))))
t(lambda: list(reversed(memoryview(b"abcdef").cast("B", [2, 3]))))
m = memoryview(bytearray(b"abcdef"))
for key in (6, -7, 0.0, "a", (), (0,), (0, 0), (slice(0, 1), 0), (0, slice(0, 1)), (slice(0, 1), slice(0, 1, 2)), (0, "a"), ..., (...,), slice(None, None, 0), slice("a", 2)):
    t(lambda: bytes(m[key])); t(m.__setitem__, key, b"a")
t(m.__setitem__, slice(1, 1), b"a"); t(m.__setitem__, slice(0, 2), b"a"); t(m.__setitem__, 0, b""); t(m.__setitem__, slice(0, 1), "a"); t(m.__setitem__, slice(0, 1), 5)
g = m.cast("B", [2, 3])
for key in (0, (0, 1), (0, 3), (2, 0), (0,), (0, 1, 2), slice(0, 1), (slice(0, 1), 0), (slice(0, 1), slice(0, 1)), "a"): t(lambda: g[key].tolist() if isinstance(key, slice) else g[key]); t(g.__setitem__, key, 7)
m[0:3] = m[2:5]; print(bytes(m)); m[2:5] = m[0:3]; print(bytes(m))
v = memoryview(b"abcdef"); h = hash(v); v.release(); print(hash(v) == h == hash(b"abcdef")); w = memoryview(b"abc"); w.release(); t(hash, w)
for f in (bytes, len, list, lambda v: v[0], lambda v: v.format, lambda v: v.shape, lambda v: v.tolist(), lambda v: v.obj, lambda v: v.nbytes, lambda v: v.hex(), lambda v: v.cast("B"), lambda v: v.__enter__(), memoryview, reversed, lambda v: v[0:1], lambda v: v.toreadonly()): t(f, v)
print("released memory" in str(v), "released memory" in repr(v), v == v, v == memoryview(b"abcdef"), v == b"abcdef", v != b"abcdef"); v.release()
t(memoryview); t(memoryview, b"a", b"b"); t(memoryview, object=b"a", x=1); t(memoryview, b"a", object=b"b"); t(memoryview, {})
e = memoryview(array.array("H", [0x3c00, 0xc000])).cast("B").cast("e"); print(e.tolist(), e.format, e[1]); x = memoryview(bytearray(4)).cast("e"); x[1] = 1.5; print(x.tolist(), x.tobytes(), x == e); t(x.__setitem__, 0, 1e9); t(x.__setitem__, 0, "a")
class Shrink:
    def __init__(self, v): self.v = v
    def __index__(self): self.v.release(); return 0
for f in (lambda v, i: v[i], lambda v, i: bytes(v[i:2]), lambda v, i: v.__setitem__(i, 1), lambda v, i: v.__setitem__(1, i), lambda v, i: v.__setitem__(slice(i, 1), b"a")):
    v = memoryview(bytearray(b"abcd")); t(f, v, Shrink(v))
class My: pass
class Source(bytearray): pass
s = Source(b"abc"); s.view = memoryview(s); s.o = My(); r = weakref.ref(s.o); del s; gc.collect(); print(r() is None)
class SourceB(bytes): pass
s = SourceB(b"abc"); s.view = memoryview(s); s.o = My(); r = weakref.ref(s.o); del s; gc.collect(); print(r() is None)
o = My(); o.view = memoryview(b"abc"); o.me = o; r = weakref.ref(o); del o; gc.collect(); print(r() is None)
