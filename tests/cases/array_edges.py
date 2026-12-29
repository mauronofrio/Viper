# array: files, pickled iterators, comparisons with NaN, wrong operands; struct on views; %a.
import array
import collections.abc
import copy
import io
import operator
import os
import pickle
import struct
import tempfile


def tell(f, *a):
    try:
        print(f(*a))
    except Exception as e:
        print(type(e).__name__, e)


a = array.array("i", [1, -2, 70000])
path = os.path.join(tempfile.mkdtemp(), "data")
for mode in ("wb", "ab"):
    with open(path, mode) as f:
        print(f.write(a), f.write(memoryview(a)), f.write(array.array("d", [1.5])))
with open(path, "rb") as f:
    raw = f.read()
print(len(raw), raw[:12] == a.tobytes(), raw[12:24] == a.tobytes(), struct.unpack_from("d", raw, 24))
with open(path, "rb", buffering=0) as f:
    b = array.array("i")
    b.fromfile(f, 3)
    print(b)
os.remove(path)
b = io.BytesIO()
print(b.write(a), b.getvalue() == a.tobytes())

for bad in (None, 5, 1.5, object):
    tell(array.array, "i", bad)
for f in ("__mul__", "__imul__", "__add__", "__iadd__"):
    tell(getattr(a, f), "bad")
for bad in ("bad", 1.5):
    try:
        a * bad
    except TypeError as e:
        print("TypeError")
n = float("nan")
for x, y in (([n], [n]), ([1.0, n], [1.0, n]), ([1.0], [n]), ([n, 1.0], [n, 2.0])):
    x, y = array.array("d", x), array.array("d", y)
    print([f(x, y) for f in (operator.eq, operator.ne, operator.lt, operator.le, operator.gt, operator.ge)], x == x)

for make in (iter, reversed):
    it = make(a)
    next(it)
    for proto in range(pickle.HIGHEST_PROTOCOL + 1):
        print(list(pickle.loads(pickle.dumps(it, proto))), end=" ")
    print(list(copy.copy(it)))
it = iter(a)
it.__setstate__(2)
print(list(it), list(it))
print(isinstance(a, collections.abc.MutableSequence), isinstance(a, collections.abc.Sequence), issubclass(array.array, collections.abc.MutableSequence))


class Slots(array.array):
    __slots__ = ["offset"]


s = Slots("i", [1])
s.offset = 3
print(s, s.offset)
tell(setattr, s, "color", 1)
tell(setattr, a, "color", 1)

for view in (memoryview(bytearray(8)), memoryview(array.array("h", [0] * 4)), memoryview(array.array("B", bytes(8)))):
    struct.pack_into("<I", view, 2, 0x01020304)
    print(view.tobytes())
it = struct.iter_unpack(">H", bytes(6))
print(operator.length_hint(it), next(it), operator.length_hint(it), type(it).__name__)
tell(type(it))
print("%a %a %5.3a|" % ("é", b"x", "abcdef"), b"%a" % "é")
tell(lambda: "%c" % "ab")
tell(lambda: "%c" % 1.5)
tell(lambda: "%c" % -1)
