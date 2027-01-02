import copy, math, warnings
import numpy as np
from collections import Counter
warnings.simplefilter("ignore")
def err(f):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
a = np.arange(6).reshape(2, 3)
err(lambda: a + None); err(lambda: "x" + a); err(lambda: np.array(["a"]) * 2.0); err(lambda: ~np.array([1.5])); err(lambda: a["k"]); err(lambda: a[5]); err(lambda: a[:, 9]); err(lambda: a @ a); err(lambda: np.float64(1) + "a"); err(lambda: np.int64(3) + None); err(lambda: len(np.int64(3))); err(lambda: np.int64("x")); err(lambda: np.array([True]) - np.array([True])); err(lambda: iter(np.array(1))); err(lambda: np.arange(3)[np.arange(4) > 1]); err(lambda: np.arange(3).foo)
print(np.int64(5) + 1, np.int64(5) + 1.5, 1 + np.int32(5), type(np.int32(5) + 1).__name__, type(np.float32(1) * 2.0).__name__, type(np.float32(1) + np.float64(1)).__name__, type(np.int32(1) + np.int64(1)).__name__, type(np.int8(1) / np.int8(2)).__name__, type(5 / np.int64(2)).__name__, type(np.True_ + np.True_).__name__, type(np.bool_(1) & True).__name__)
print(np.int64(7) // 2, np.int64(-7) % 3, np.int64(2) ** 10, -np.int64(3), ~np.int64(3), np.int64(6) & 3, np.int64(1) << 4, divmod(np.float64(7), 2), np.float64(7) // 2, abs(np.float64(-1.5)), round(np.float64(2.5)), int(np.float64(3.9)), float(np.int64(3)), complex(np.float64(1)) if False else 0, np.float64(2) == 2, np.int64(2) in [1, 2], {np.int64(1): "a"}[1], hash(np.float64(1.5)) == hash(1.5))
print([1, 2] * np.int64(2), np.int64(1) + [1, 2], range(5)[np.int64(2)], [10, 20, 30][np.int64(1)], "ab" * np.int64(2), math.sqrt(np.float64(4)), math.floor(np.float32(2.5)), sum(a[0]), min(a[1]), max(np.array([1.5, 2.5])), sorted(a[0], reverse=True), list(range(np.int64(3))), str(np.int64(3)), repr(np.float64(3)), "%s" % np.float64(0.1), f"{np.int64(3)!r} {np.float64(2):.1f} {np.str_('a'):>3}", isinstance(np.float64(1), float), isinstance(np.int64(1), int), np.float64(3).is_integer(), "abc"[:np.int64(2)])
print(Counter(np.array([1, 1, 2]).tolist()), dict(zip(np.array(["a", "b"]), np.array([1, 2]))), {int(k): int(v) for k, v in zip(*np.unique([1, 1, 2], return_counts=True))}, set(np.array([1, 2, 2])), tuple(np.array([1.5])), [*a], a.tolist(), any(a[0] > 1), all(a[0] < 5))
b = copy.deepcopy(a); b[0, 0] = 99; c = copy.copy(a); c[0, 0] = 5; print(a, b[0], c[0]); x, y = np.array([1, 2]); print(x, y);
class Vec:
    def __init__(self, d): self.d = np.asarray(d, dtype=float)
    def __mul__(self, k): return Vec(self.d * k)
    __rmul__ = __mul__
    def __repr__(self): return f"Vec({self.d})"
    def __len__(self): return len(self.d)
print(Vec([1, 2]) * 3, 2 * Vec([1, 2]))
def softmax(z): e = np.exp(z - z.max(axis=-1, keepdims=True)); return e / e.sum(axis=-1, keepdims=True)
print(softmax(np.array([[1.0, 2, 3], [1, 1, 1]])))
g = np.zeros((5, 5), int); g[1:4, 2] = 1
for _ in range(3): n = sum(np.roll(g, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1) if (i, j) != (0, 0)); g = ((n == 3) | ((g == 1) & (n == 2))).astype(int)
print(g)
X = np.c_[np.ones(20), np.linspace(0, 1, 20)]; Y = X @ [2, 3]; w = np.zeros(2)
for _ in range(2000): w -= 0.5 * X.T @ (X @ w - Y) / 20
print(w.round(4)); s = np.ones(30, bool); s[:2] = False
for i in range(2, 6):
    if s[i]: s[i * i::i] = False
print(np.nonzero(s)[0]); o = np.array([1, "a", [2]], dtype=object); print(o, o[2], o.dtype, len(o)); o[0] = None; print(o == None, np.array([{"a": 1}, {"a": 2}])[1]["a"])
v = a.view(); v[0, 0] = 7; print(a[0, 0], v.base is a, a.astype("f4").dtype.name, a.dtype.kind, a.dtype.char, a.data if False else "", np.frombuffer(np.array([1.0]).tobytes()), np.array([1, 2], "<i2").tobytes(), np.array([1, 256], "i2").view("u1"), np.array([1, 2], "i4").byteswap())
f = np.array([[1.5, np.nan], [3, 4]]); print(f[~np.isnan(f).any(axis=1)], np.nanmean(f, axis=0), np.where(np.isnan(f), 0, f)); it = iter(a); print(next(it), next(it)); print(np.array([3, 4]).dot([1, 2]), a.T.copy().flags.c_contiguous, np.ascontiguousarray(a.T).ravel())
t = np.array(["apple", "fig"]); print(t.dtype, np.char.upper(t) if False else "", t[0].upper(), t == "fig", "fig" in t, t.tolist(), np.array(["a", "bbb"]).itemsize, np.concatenate([t, ["kiwis!"]]).dtype); t[1] = "blackberry"; print(t)
print(issubclass(np.memmap, np.ndarray), isinstance(np.arange(3), (np.memmap, np.matrix)))
