import numpy as np
import _nd


def as_strided(x, shape=None, strides=None, subok=False, writeable=True):
    x = np.asarray(x)
    r = _nd.view(x, x.shape if shape is None else shape, x.strides if strides is None else strides, 0)
    if not writeable:
        r.flags.writeable = False
    return r


def sliding_window_view(x, window_shape, axis=None, *, subok=False, writeable=False):
    x = np.asarray(x)
    w = tuple(window_shape) if hasattr(window_shape, "__iter__") else (window_shape,)
    ax = tuple(range(x.ndim)) if axis is None else tuple(a % x.ndim for a in (axis if isinstance(axis, tuple) else (axis,)))
    if len(w) != len(ax):
        raise ValueError(f"Must provide window_shape for all dimensions of `x`; got window_shape of length {len(w)} but `x.ndim` is {x.ndim}.")
    s = list(x.shape)
    for a, n in zip(ax, w):
        if s[a] < n:
            raise ValueError("window shape cannot be larger than input array shape")
        s[a] -= n - 1
    r = _nd.view(x, tuple(s) + w, x.strides + tuple(x.strides[a] for a in ax), 0)
    r.flags.writeable = writeable
    return r


broadcast_to, broadcast_arrays, broadcast_shapes = np.broadcast_to, np.broadcast_arrays, np.broadcast_shapes
