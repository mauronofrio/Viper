import numpy as np
from numpy import linalg
a = np.array([[1, 2, 3], [4, 5, 6]])
print(a); print(repr(a * 2 + 1), a.shape, a.dtype, a.sum(), a.sum(axis=0), len(a), a.T.tolist())
print(a[0], a[1, 2], a[:, 1], a[a > 2], (a == a).all(), a.mean(), 10 - a, 2 ** a[0], a @ a.T, -a[0])
b = a.astype(np.float64); b[0, 0] = 9.5; b[1] += 1; b[:, 2] = [7, 8]; print(b)
for row in a: print(row, type(row).__name__, end=" ")
print()
print([int(x) for x in a[0]], float(a[0, 1]), 3 in a, list(a[0]), sorted([a[0, 2], a[0, 0]]), max(a[0]))
print(np.linspace(0, 1, 5), np.arange(3, dtype="int8").nbytes, np.pi, linalg.det(np.eye(3) * 2), np.zeros((2, 2)))
print(isinstance(a, np.ndarray), isinstance(3, np.ndarray), isinstance(a[0, 0], np.integer), f"{a[0, 0]:03d} {np.float64(1.5):.3f} {a[0]}", str(a[0]), bool(a[0, 0]))
try: a.reshape(4, 4)
except ValueError as e: print(type(e).__name__, e)
try: linalg.inv(np.zeros((2, 2)))
except linalg.LinAlgError as e: print("LinAlgError", e)
try: a[7]
except IndexError as e: print(e)
print(np.apply_along_axis(lambda r: r.sum() * 2, 1, a), np.vectorize(lambda x: x + 1)(a[0]))
v = [3, 1, 2]; np.random.default_rng(1).shuffle(v); print(sorted(v), len(v))
d = {a[0, 0]: "one"}; print(d[1], 1 in d, a[0, 0] == 1, hash(a[0, 0]) == hash(1), a[0, 0] + 1, 1 + a[0, 0], 1.5 * a[0, 1], a[0, 0] < 2, 2 > a[0, 0])
with np.errstate(divide="ignore"): print(np.array([1.0]) / 0)
print(np.concatenate([a, a]).shape, np.unique(np.array([1, 1, 2]), return_counts=True), np.where(a > 3, a, 0), np.array([1, 2]).tolist() == [1, 2])
x, y = np.meshgrid([1, 2], [3, 4]); print(x, y); a.flags.writeable = False
try: a[0, 0] = 1
except ValueError as e: print(e)
print(round(np.float64(2.567), 1), abs(np.int64(-3)), divmod(np.int64(7), 2), np.int64(5) // 2, int(np.int64(5)))
