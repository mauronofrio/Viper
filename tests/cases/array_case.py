from array import array, typecodes, ArrayType
import copy, struct
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
a = array("i", [1, 2, 3]); print(a, a.typecode, a.itemsize, len(a), a[0], a[-1], a[1:], list(a), 2 in a, typecodes, ArrayType is array)
for f in (lambda: array("d", [1, 2.5]), lambda: array("u", "héllo"), lambda: array("w", "a😀"), lambda: array("b", b"\x01\xff"), lambda: array("B", b"\x01\xff"), lambda: array("H", b"\x01\x00\x02\x00"), lambda: array("i"), lambda: array("u"), lambda: array("f", [0.1]), lambda: array("Q", [2 ** 64 - 1]),
          lambda: array("b", [200]), lambda: array("B", [-1]), lambda: array("i", [1.5]), lambda: array("i", "ab"), lambda: array("x"), lambda: array("i", ["a"]), lambda: array("H", b"abc"), lambda: array("q", [2 ** 63]), lambda: array("d", ["x"]), lambda: array("u", [1]), lambda: array("H", [70000]), lambda: array("I", [2 ** 32]), lambda: array("i", 5), lambda: array(), lambda: a + array("d"), lambda: a + [1], lambda: a[10], lambda: a.index(9), lambda: a.remove(9), lambda: array("i").pop(), lambda: array("i", range(3))): t(f)
b = array("i", [5, 6]); b.append(7); b.extend([8, 9]); b.extend(a); b.insert(0, 4); b.insert(-1, 99); print(b, b.pop(), b.pop(0), b.count(1), b.index(6)); b.remove(99); b.reverse(); print(b, b + a, a * 2, 2 * a)
b += a; b *= 2; print(b); b[0] = 100; b[1:3] = array("i", [1]); del b[0]; del b[::2]; print(b, b.tolist()); b.fromlist([1, 2]); print(b)
t(lambda: b.__setitem__(0, "x")); t(lambda: b.__setitem__(slice(0, 1), [1])); t(lambda: b.extend(array("d", [1.0])))
print(a == array("i", [1, 2, 3]), a == array("d", [1, 2, 3]), a < array("i", [1, 3]), a != b, a == [1, 2, 3], bool(array("i")))
print(a.tobytes(), array("d", [1.5]).tobytes(), array("u", "hi").tounicode(), bytes(a), len(memoryview(a.tobytes())))
c = array("h"); c.frombytes(b"\x01\x02\x03\x04"); print(c); c.byteswap(); print(c); t(lambda: c.frombytes(b"\x01")); print([x * 2 for x in a], sum(a), max(a), sorted(array("i", [3, 1, 2])), copy.copy(a), copy.deepcopy(a), a.buffer_info()[1])
import io
f = io.BytesIO(); a.tofile(f); f.seek(0); d = array("i"); d.fromfile(f, 2); print(d); t(lambda: d.fromfile(f, 5)); print(d); print(struct.unpack("<3i", a)); print(isinstance(a, array), type(a), [array(k).itemsize for k in typecodes])
