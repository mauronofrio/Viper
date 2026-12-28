"""numpy.linalg on top of the native engine. Eigenvectors and singular vectors may have the opposite sign of LAPACK's."""
import math

import _nd
import numpy as np


class LinAlgError(ValueError): pass


def _float(a):
    a = np.asarray(a)
    if a.dtype.kind not in "biuf" or a.dtype == np.float16:
        raise TypeError(f"array type {a.dtype} is unsupported in linalg")
    return a


def _kind(*arrays): return np.float32 if all(a.dtype == np.float32 for a in arrays) else np.float64


def _square(a):
    if a.ndim < 2:
        raise LinAlgError(f"{a.ndim}-dimensional array given. Array must be at least two-dimensional")
    if a.shape[-1] != a.shape[-2]:
        raise LinAlgError("Last 2 dimensions of the array must be square")


def _each(f, a):
    """Applies f to every matrix of a stack; f may return several arrays."""
    if a.ndim == 2:
        return f(a)
    flat = a.reshape((-1,) + a.shape[-2:])
    out = [f(m) for m in flat]
    lead = a.shape[:-2]
    if isinstance(out[0], tuple):
        return tuple(np.stack([np.asarray(o[i]) for o in out]).reshape(lead + np.shape(out[0][i])) for i in range(len(out[0])))
    return np.stack([np.asarray(o) for o in out]).reshape(lead + np.shape(out[0]))


def slogdet(a):
    a = _float(a)
    _square(a)
    k = _kind(a)

    def one(m):
        lu, p, s = _nd.lu(m)
        total = 0.0
        for x in np.diagonal(lu).tolist():
            if x == 0:
                return k(0), k(-np.inf)
            if x < 0:
                s, x = -s, -x
            total += math.log(x)
        return k(s), k(total)
    s, l = _each(one, a)
    return SlogdetResult(s, l)


def det(a):
    s, l = slogdet(a)                       # numpy's way too, with the same rounding
    with np.errstate(all="ignore"):
        return s * np.exp(l)


def _solve(a, b):
    lu, p, s = _nd.lu(a)
    if (np.diagonal(lu) == 0).any():
        raise LinAlgError("Singular matrix")
    return _nd.lu_solve(lu, p, b)


def solve(a, b):
    a, b = _float(a), _float(b)
    _square(a)
    k, n = _kind(a, b), a.shape[-1]
    vec = b.ndim == 1
    if b.shape[0 if vec else -2] != n:
        raise ValueError(f"solve{'1' if vec else ''}: Input operand 1 has a mismatch in its core dimension 0, with gufunc signature "
                         f"{'(m,m),(m)->(m)' if vec else '(m,m),(m,n)->(m,n)'} (size {b.shape[0 if vec else -2]} is different from {n})")
    if vec:
        b = b.reshape(n, 1)
    if a.ndim == 2 and b.ndim == 2:
        r = _solve(a, b)
    else:
        lead = np.broadcast_shapes(a.shape[:-2], b.shape[:-2])
        x, y = np.broadcast_to(a, lead + a.shape[-2:]), np.broadcast_to(b, lead + b.shape[-2:])
        r = np.empty(y.shape)
        for i in np.ndindex(*lead):
            r[i] = _solve(x[i], y[i])
    return (r[..., 0] if vec else r).astype(k)


def inv(a):
    a = _float(a)
    _square(a)
    e = np.eye(a.shape[-1])
    return _each(lambda m: _solve(m, e), a).astype(_kind(a))


def cholesky(a, /, *, upper=False):
    a = _float(a)
    _square(a)

    def one(m):
        r = _nd.cholesky(m)
        if r is None:
            raise LinAlgError("Matrix is not positive definite")
        return r
    r = _each(one, a.swapaxes(-1, -2) if upper else a).astype(_kind(a))
    return r.swapaxes(-1, -2) if upper else r


def _finite(a):
    if not np.isfinite(a).all():
        raise LinAlgError("Array must not contain infs or NaNs")


def eigh(a, UPLO="L"):
    a = _float(a)
    _square(a)
    if UPLO.upper() not in ("L", "U"):
        raise ValueError("UPLO argument must be 'L' or 'U'")
    k = _kind(a)
    w, v = _each(lambda m: _nd.eigh(m, UPLO.upper() == "L"), a)
    return EighResult(w.astype(k), v.astype(k))


def eigvalsh(a, UPLO="L"): return eigh(a, UPLO)[0]


def eig(a):
    a = _float(a)
    _square(a)
    _finite(a)

    def one(m):
        r = _nd.eig(m)
        if r is None:
            raise NotImplementedError("this matrix has complex eigenvalues, that Viper does not support")
        return r
    k = _kind(a)
    w, v = _each(one, a)
    return EigResult(w.astype(k), v.astype(k))


def eigvals(a): return eig(a)[0]


def svd(a, full_matrices=True, compute_uv=True, hermitian=False):
    a = _float(a)
    if a.ndim < 2:
        raise LinAlgError(f"{a.ndim}-dimensional array given. Array must be at least two-dimensional")
    k = _kind(a)

    def one(m):
        u, s, vt, flip = _nd.svd(m)
        if flip:
            u, vt = vt.T, u.T
        if not full_matrices:
            u, vt = u[:, :len(s)], vt[:len(s)]
        return u, s, vt
    u, s, vt = _each(one, a)
    return SVDResult(u.astype(k), s.astype(k), vt.astype(k)) if compute_uv else s.astype(k)


def svdvals(x): return svd(x, compute_uv=False)


def qr(a, mode="reduced"):
    a = _float(a)
    if mode not in ("reduced", "complete", "r"):
        raise ValueError(f"Unrecognized mode '{mode}'")
    k = _kind(a)
    q, r = _each(lambda m: _nd.qr(m, mode == "complete"), a)
    return r.astype(k) if mode == "r" else QRResult(q.astype(k), r.astype(k))


def pinv(a, rcond=None, hermitian=False, *, rtol=None):
    a = _float(a)
    rcond = rtol if rcond is None else rcond
    if rcond is None:
        rcond = 1e-15 if rtol is None else rtol
    u, s, vt = svd(a, full_matrices=False)
    big = s > np.asarray(rcond)[..., None] * s.max(-1, keepdims=True)
    s = np.divide(1, s, where=big, out=np.zeros_like(s))
    return np.matmul(vt.swapaxes(-1, -2), s[..., None] * u.swapaxes(-1, -2))


def matrix_rank(A, tol=None, hermitian=False, *, rtol=None):
    a = _float(A)
    if a.ndim < 2:
        return int(not (a == 0).all())
    s = svd(a, compute_uv=False)
    if tol is None:
        r = max(a.shape[-2:]) * np.finfo(s.dtype).eps if rtol is None else rtol
        tol = s.max(-1, keepdims=True) * r
    return np.count_nonzero(s > tol, axis=-1) if a.ndim > 2 else np.int64(np.count_nonzero(s > tol))


def lstsq(a, b, rcond=None):
    a, b = _float(a), _float(b)
    vec = b.ndim == 1
    if a.ndim != 2:
        raise LinAlgError(f"{a.ndim}-dimensional array given. Array must be two-dimensional")
    y = b[:, None] if vec else b
    m, n = a.shape
    if m != len(y):
        raise LinAlgError("Incompatible dimensions")
    k = _kind(a, b)
    if rcond is None:
        rcond = np.finfo(k).eps * max(m, n)
    u, s, vt = svd(a, full_matrices=False)
    keep = s > (s[0] if len(s) else 0) * rcond
    rank = int(np.count_nonzero(keep))
    x = vt[keep].T @ ((u[:, keep].T @ y) / s[keep][:, None])
    res = np.sum((y - a @ x) ** 2, axis=0) if rank == n and m > n else np.empty(0)
    return (x[:, 0] if vec else x).astype(k), res.astype(k), rank, s


def matrix_power(a, n):
    a = np.asarray(a)
    _square(a)
    if n < 0:
        a, n = inv(a), -n
    r = np.eye(a.shape[-1], dtype=a.dtype)
    if a.ndim > 2:
        r = np.broadcast_to(r, a.shape).copy()
    while n:
        if n & 1:
            r = r @ a
        n >>= 1
        if n:
            a = a @ a
    return r


def multi_dot(arrays, *, out=None):
    if len(arrays) < 2:
        raise ValueError("Expecting at least two arrays.")
    r = arrays[-1]
    for a in arrays[-2::-1]:
        r = np.dot(a, r)
    return r


def norm(x, ord=None, axis=None, keepdims=False):
    x = np.asarray(x)
    if x.dtype.kind != "f":
        x = x.astype(np.float64)
    if axis is None:
        if ord is None or (ord == "fro" and x.ndim == 2) or (ord == 2 and x.ndim == 1):
            v = x.ravel()
            r = np.sqrt(np.dot(v, v))
            return r.reshape((1,) * x.ndim) if keepdims else r
        axis = tuple(range(x.ndim))
    elif not isinstance(axis, tuple):
        axis = (axis,)
    if len(axis) == 1:
        ax, a = axis[0], np.abs(x)
        if ord is None or ord == 2:
            return np.sqrt((x * x).sum(ax, keepdims=keepdims))
        if ord == np.inf:
            return a.max(ax, keepdims=keepdims)
        if ord == -np.inf:
            return a.min(ax, keepdims=keepdims)
        if ord == 0:
            return (x != 0).astype(x.dtype).sum(ax, keepdims=keepdims)
        if ord == 1:
            return a.sum(ax, keepdims=keepdims)
        if isinstance(ord, str):
            raise ValueError(f"Invalid norm order '{ord}' for vectors")
        return (a ** ord).sum(ax, keepdims=keepdims) ** (1.0 / ord)
    if len(axis) != 2:
        raise ValueError("Improper number of dimensions to norm.")
    p, q = (np._axis(i, x.ndim) for i in axis)
    if p == q:
        raise ValueError("Duplicate axes given.")
    m = np.moveaxis(x, (p, q), (-2, -1))
    if ord is None or ord in ("fro", "f"):
        r = np.sqrt((m * m).sum((-2, -1)))
    elif ord in (1, -1):
        s = np.abs(m).sum(-2)
        r = s.max(-1) if ord == 1 else s.min(-1)
    elif ord in (np.inf, -np.inf):
        s = np.abs(m).sum(-1)
        r = s.max(-1) if ord > 0 else s.min(-1)
    elif ord in (2, -2, "nuc"):
        s = svd(m, compute_uv=False)
        r = s.sum(-1) if ord == "nuc" else s.max(-1) if ord == 2 else s.min(-1)
    else:
        raise ValueError("Invalid norm order for matrices.")
    return np.expand_dims(r, (p, q)) if keepdims else r


def vector_norm(x, /, *, axis=None, keepdims=False, ord=2):
    return norm(np.asarray(x).ravel(), ord) if axis is None and not keepdims else norm(x, ord, axis, keepdims)


def matrix_norm(x, /, *, keepdims=False, ord="fro"): return norm(x, ord, (-2, -1), keepdims)


def cond(x, p=None):
    x = _float(x)
    if p is None or p == 2:
        s = svd(x, compute_uv=False)
        with np.errstate(all="ignore"):
            return s[..., 0] / s[..., -1]
    return norm(x, p, (-2, -1)) * norm(inv(x), p, (-2, -1))


def tensorinv(a, ind=2):
    a = np.asarray(a)
    n = int(np.prod(a.shape[ind:]))
    return inv(a.reshape(n, -1)).reshape(a.shape[ind:] + a.shape[:ind])


cross, outer, tensordot, matmul, trace, diagonal, vecdot, matrix_transpose = np.cross, np.outer, np.tensordot, np.matmul, np.trace, np.diagonal, np.vecdot, np.matrix_transpose

from collections import namedtuple
SlogdetResult = namedtuple("SlogdetResult", ["sign", "logabsdet"])
EighResult = namedtuple("EighResult", ["eigenvalues", "eigenvectors"])
EigResult = namedtuple("EigResult", ["eigenvalues", "eigenvectors"])
SVDResult = namedtuple("SVDResult", ["U", "S", "Vh"])
QRResult = namedtuple("QRResult", ["Q", "R"])
