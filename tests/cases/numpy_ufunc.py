import warnings
import numpy as np
warnings.simplefilter("always"); warnings.showwarning = lambda m, c, *a, **k: print("W:", c.__name__, m)
x = np.array([1.0, -2.0, 0.0, 4.0]); i = np.array([7, -7, 0, 3])
for f in (np.negative, np.absolute, np.sign, np.square, np.floor, np.ceil, np.trunc, np.rint, np.isnan, np.isfinite, np.signbit, np.logical_not): print(f.__name__, f(x), f(i))
for f in (np.exp, np.sin, np.cos, np.tanh, np.arctan, np.cbrt, np.expm1, np.exp2, np.radians, np.degrees): print(f.__name__, np.round(f(x), 12), f(i).dtype)
print(np.sqrt(x)); print(np.log(x)); print(1 / x); print(x / 0); print(i // 0); print(i % 0)
for f in (np.add, np.subtract, np.multiply, np.divide, np.floor_divide, np.remainder, np.fmod, np.maximum, np.minimum, np.equal, np.less, np.greater_equal, np.logical_and, np.logical_xor, np.copysign, np.hypot): print(f.__name__, f(x, 2), f(i, 3), f(i, x.astype(np.float32) + 9))
for f in (np.bitwise_and, np.bitwise_or, np.bitwise_xor, np.left_shift, np.right_shift, np.gcd, np.lcm): print(f.__name__, f(i, 3))
print(2 ** i[:1], i ** 2, x ** 0.5, x ** 2, np.power(2.0, i), ~i, ~np.array([True, False]), -x, +x, abs(i))
try: i ** -1
except ValueError as e: print(e)
for t in ("i1", "u1", "i4", "u8", "f2", "f4", "?"):
    a = np.array([1, 2, 0], dtype=t); print(t, (a + 1).dtype, (a + 1.5).dtype, (a + a).dtype, (a / 2).dtype, (a * np.int64(3)).dtype, (a + np.arange(3, dtype="i2")).dtype, a.sum().dtype, a.mean().dtype, np.sqrt(a).dtype)
print(np.array([200], "u1") + np.array([100], "u1"), np.int8(100) + np.int8(100), np.array([127], "i1") + 1)
try: np.array([1], "u1") + 300
except OverflowError as e: print(e)
print(np.add.reduce([1, 2, 3]), np.add.accumulate([1, 2, 3]), np.multiply.outer([1, 2], [3, 4]), np.maximum.reduce([[1, 5], [7, 2]]), np.maximum.accumulate([1, 3, 2]), np.logical_or.reduce([0, 0, 1]), np.subtract.reduce([10, 1, 2]))
a = np.zeros(4, int); np.add.at(a, [0, 0, 2], 1); print(a, np.add.reduceat(np.arange(8), [0, 4, 6]))
o = np.empty(4); r = np.add(x, 1, out=o); print(o, r is o, np.add(x, 1, where=x > 0, out=np.zeros(4)))
a = np.arange(4); a += 2; a *= 3; print(a); a //= 2; a -= 1; a %= 4; a <<= 1; a |= 1; a ^= 3; print(a)
try: a += 1.5
except TypeError as e: print(type(e).__name__, e)
try: a /= 2
except TypeError as e: print(type(e).__name__)
try: np.arange(3) + np.arange(4)
except ValueError as e: print(e)
try: np.arange(3) + "a"
except TypeError as e: print(type(e).__name__)
print(np.arange(3) == np.arange(3), (np.arange(3) == "a"), np.array(["a", "b"]) == "a", np.array(["a", "b"]) < "b", np.array([1, 2]) == None)
print(np.modf(np.array([1.5, -2.25])), np.frexp(8.0), np.clip(i, -1, 4), np.clip(x, 0, None), np.divmod(i, 2), np.isclose(0.1 + 0.2, 0.3), np.allclose([1, 2], [1, 2.1]))
print(np.arctan2(1, x), np.logaddexp(1, 2), np.nextafter(1, 2), np.heaviside(x, 0.5), np.float_power(2, 3), np.reciprocal(np.array([2.0, 4])), np.round(np.array([1.25, 2.35, 15.5]), 1), np.round(1234, -2), np.around(2.5))
with np.errstate(all="raise"):
    try: np.array([1.0]) / 0
    except FloatingPointError as e: print(e)
with np.errstate(all="ignore"): print(np.log(np.array([0.0, -1])), np.float64(1) / 0, np.array([1e308]) * 10)
print(np.float64(1e308) * 10, np.exp(np.float32(100)), np.int64(2**62) * 2, np.float64(1) / 0)
print(np.add, np.sin.nin, np.vectorize(lambda a, b: a if a > b else b)([1, 5], [3, 2]), np.sum(np.array([1, 2, 3]) > 1), np.interp([0.5, 1.5, 9], [0, 1, 2], [0, 10, 20]), np.nan_to_num([np.nan, np.inf, 1]))
