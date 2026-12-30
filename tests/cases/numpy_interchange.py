"""Arrays that share memory with other objects, and numpy.testing."""
import numpy as np
testing = np.testing


def show(f, *a, **k):
    try:
        print(f(*a, **k))
    except Exception as e:
        print(type(e).__name__, str(e))


a = np.arange(6, dtype="u2").reshape(2, 3)
i = a.__array_interface__
print(i["shape"], i["typestr"], i["strides"], i["descr"], i["version"], i["data"][1], sorted(i), a.T.__array_interface__["strides"])
m = a.data
print(m.format, m.shape, m.strides, m.itemsize, m.readonly, m.tolist(), m.nbytes, m.obj is a)
a[0, 1] = 500
print(m.tolist(), bytes(a.data)[:4], bytes(memoryview(a[1])))
v = memoryview(np.arange(5, dtype="i4"))
v[2] = 77
print(v.tolist(), v.obj)
print([memoryview(np.zeros(1, t)).format for t in ("?", "i1", "u1", "i2", "i4", "u4", "f4", "f8")])
r = np.arange(3); r.flags.writeable = False; print(r.data.readonly, r.__array_interface__["data"][1])


class Has:
    def __init__(self, **k): self.__array_interface__ = k


x = np.asarray(Has(data=b"abcdef", shape=(2, 3), typestr="|u1", version=3)); print(x, x.flags.writeable)
x = np.asarray(Has(data=b"abcdef", shape=(3,), typestr="<u2", version=3)); print(x)
print(np.array(Has(data=b"abcdef", shape=(3, 2), typestr="|u1", version=3), dtype="f4"))
y = np.asarray(Has(**{**a.__array_interface__})); y[1, 1] = 9; print(a)
print(np.asarray(Has(**a.T.__array_interface__)))
show(np.asarray, Has(data=b"ab", shape=(2,), typestr="|zz", version=3))
show(np.asarray, Has(data=b"ab", typestr="|u1", version=3))
b = bytearray(8)
f = np.frombuffer(b, "u2"); f[1] = 258; print(b, f.flags.writeable, f.flags.owndata)
show(b.extend, b"xx")
b[0] = 5; print(f)
f = np.frombuffer(b, "u1", 3, 1); print(f)
c = np.frombuffer(b"abcd", "u1"); show(c.__setitem__, 0, 1); print(c, c.base)
print(np.frombuffer(np.arange(4, dtype="i2"), "u1"), np.frombuffer(memoryview(b"abcdef")[1:4], "u1"))
show(np.frombuffer, b"abc", "u2"); show(np.frombuffer, b"abcd", "u2", 3); show(np.frombuffer, b"ab", "u1", -1, 5); show(np.frombuffer, 5); show(np.frombuffer, b"")

testing.assert_array_equal([1, 2, np.nan], [1, 2, np.nan])
testing.assert_equal({"a": [1, (2, 3)], "b": np.arange(3)}, {"a": [1, (2, 3)], "b": np.arange(3)})
testing.assert_allclose([1.0, 2.0], [1.0, 2.0 + 1e-9])
testing.assert_almost_equal(1.00000001, 1.0)
testing.assert_array_almost_equal([1.0000001, np.inf], [1.0, np.inf])
testing.assert_array_less([1, 2], [2, 3])
testing.assert_(True)
show(testing.assert_, False, "no")
show(testing.assert_array_equal, [1, 2, 3], [1, 2, 4])
show(testing.assert_array_equal, [1, 2, 3], [1, 2])
show(testing.assert_array_equal, [1, 2], [1.0, 2.0], strict=True)
show(testing.assert_array_equal, [1.0, np.nan], [np.nan, 1.0])
show(testing.assert_array_equal, [1.0, np.inf], [1.0, 2.0], "message", False)
show(testing.assert_array_equal, np.array([1, 0], "u1"), np.array([2, 0], "u1"))
show(testing.assert_array_equal, 1, [1, 2])
show(testing.assert_array_equal, ["a", "b"], ["a", "c"])
show(testing.assert_equal, 1, 2)
show(testing.assert_equal, 0.0, -0.0)
show(testing.assert_equal, float("nan"), float("nan"))
show(testing.assert_equal, [1, [2, 3]], [1, [2, 4]])
show(testing.assert_equal, {"a": 1}, {"b": 1})
show(testing.assert_equal, "a", "b", "why")
show(testing.assert_almost_equal, 1.1, 1.0, 3)
show(testing.assert_almost_equal, [1.1, 2], [1.0, 2], 3)
show(testing.assert_allclose, [1.0, 2.0], [1.0, 2.1], 0.01)
show(testing.assert_allclose, np.arange(40.0).reshape(8, 5), np.zeros((8, 5)), atol=3)
show(testing.assert_array_less, [1, 5], [2, 3])
show(testing.assert_array_equal, np.zeros((2, 2)), 0)
show(testing.assert_raises, ValueError, int, "x")
with testing.assert_raises(ZeroDivisionError):
    1 / 0
with testing.assert_raises_regex(ValueError, "invalid literal"):
    int("x")
with testing.assert_no_warnings():
    pass
import array
b = bytearray(b"ab"); x = np.asarray(b); x[0] = 99; print(repr(x), b, repr(np.array(b)), repr(np.asarray(memoryview(b"ab"))), repr(np.array(array.array("h", [1, 2]))))
print(np.asarray(memoryview(b"abcd").cast("B", (2, 2))), repr(np.array(b"ab")), np.array(array.array("d", [1.5]), dtype=int))
x = np.asarray(Has(data=b"\0\xff\2\1", shape=(4,), typestr="|b1", version=3)); print(x, x == np.array([False, True, True, True]), x.sum(), x.flags.writeable)
