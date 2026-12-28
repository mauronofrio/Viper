import numpy as np
from numpy.linalg import LinAlgError
def p(x): print(np.round(np.asarray(x) + 0.0, 8) + 0.0)
a = np.array([[4.0, 1, 2], [1, 3, 0], [2, 0, 5]]); b = np.array([1.0, 2, 3]); t = np.array([[1.0, 2], [3, 4], [5, 7]]); n = np.array([[1.0, 2, 0], [0, 3, 4], [1, 0, 6]])
p(np.linalg.det(a)); p(np.linalg.inv(a)); p(np.linalg.solve(a, b)); p(np.linalg.solve(a, np.eye(3))); p(np.linalg.slogdet(a)); p(np.linalg.cholesky(a)); p(np.linalg.det(np.stack([a, 2 * a]))); p(np.linalg.inv(np.stack([a, n])))
w, v = np.linalg.eigh(a); p(w); p(abs(v.T @ v)); p(v @ np.diag(w) @ v.T); p(np.linalg.eigvalsh(a)); w, v = np.linalg.eig(a); p(np.sort(w)); p(a @ v - v * w); p(np.sort(np.linalg.eigvals(n[:2, :2])))
u, s, vt = np.linalg.svd(t); print(u.shape, vt.shape); p(s); u, s, vt = np.linalg.svd(t, full_matrices=False); p(u * s @ vt); p(np.linalg.svd(t, compute_uv=False)); q, r = np.linalg.qr(t); p(q); p(r); p(q @ r); print(np.linalg.qr(t, mode="complete")[0].shape)
r = np.linalg.lstsq(t, b, rcond=None); p(r[0]); p(r[1]); print(r[2]); p(r[3]); p(np.linalg.pinv(t)); print(np.linalg.matrix_rank(t), np.linalg.matrix_rank(np.ones((3, 3)))); p(np.linalg.cond(a)); p(np.linalg.matrix_power(a, 3)); p(np.linalg.matrix_power(a, -1)); print(np.linalg.matrix_power(np.array([[1, 1], [1, 0]]), 10))
for o in (None, "fro", 1, -1, 2, -2, np.inf, -np.inf, "nuc"): p(np.linalg.norm(a, o))
for o in (None, 1, 2, 3, 0, np.inf, -np.inf): p(np.linalg.norm(b, o))
p(np.linalg.norm(a, axis=1)); p(np.linalg.multi_dot([a, a, b])); print(np.linalg.det(a.astype("f4")).dtype, np.linalg.inv(np.array([[1, 2], [3, 4]])).dtype)
def err(f):
    try: print(f())
    except (LinAlgError, ValueError) as e: print(type(e).__name__, e)
err(lambda: np.linalg.inv(np.ones((2, 2)))); err(lambda: np.linalg.inv(t)); err(lambda: np.linalg.cholesky(-a)); err(lambda: np.linalg.solve(a, [1, 2])); err(lambda: np.linalg.solve(np.zeros((2, 2)), [1, 2])); err(lambda: np.linalg.det(b))
h = 1 / (np.arange(20)[:, None] + np.arange(20) + 1.0) + np.eye(20); p(np.abs(np.linalg.inv(h) @ h - np.eye(20)).max()); w, v = np.linalg.eigh(h); p(np.abs(v * w @ v.T - h).max()); p(np.linalg.svd(h, compute_uv=False)); p(w)
for k in (np.zeros((3, 3)), np.eye(4), np.diag([3.0, 1, 2]), np.array([[2.0, 1], [1, 2]]), np.array([[5.0]]), np.ones((5, 5)), h * 1e-200, np.random.default_rng(1).random((60, 60))):
    k = k + k.T; w, v = np.linalg.eigh(k); t = abs(k).max() or 1; p(w / t); p([abs((v * w @ v.T - k) / t).max(), abs(v.T @ v - np.eye(len(k))).max()])
k = np.random.default_rng(2).random((50, 30)); u, s, vt = np.linalg.svd(k, full_matrices=False); p(s); p([abs(u * s @ vt - k).max(), abs(u.T @ u - np.eye(30)).max(), abs(vt @ vt.T - np.eye(30)).max()])
