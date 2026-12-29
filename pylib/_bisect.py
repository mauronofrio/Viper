"""The functions bisect has in C."""
import _viper
from operator import index as _index


def _bounds(a, lo, hi):
    """Where to look, for what is not a list or not told in plain numbers."""
    lo = _index(lo)
    if hi is not None:
        hi = _index(hi)
    for n, what in ((lo, "Python int too large to convert to C ssize_t"), (hi or 0, "cannot fit 'int' into an index-sized integer")):
        if not -2**63 <= n < 2**63:
            raise OverflowError(what)
    if lo < 0:
        raise ValueError("lo must be non-negative")
    if hi is None and isinstance(a, dict):
        raise TypeError(f"{type(a).__name__} is not a sequence")
    hi = len(a) if hi is None else hi
    if lo < hi and isinstance(a, (dict, set, frozenset)):
        raise TypeError(f"{type(a).__name__} is not a sequence" if isinstance(a, dict) else f"'{type(a).__name__}' object does not support indexing")
    return lo, hi


def bisect_right(a, x, lo=0, hi=None, *, key=None):
    if type(a) is list and hi is None and lo == 0 and type(lo) is int:
        hi = len(a)
    else:
        lo, hi = _bounds(a, lo, hi)
    while lo < hi:
        mid = (lo + hi) // 2
        if x < (a[mid] if key is None else key(a[mid])):
            hi = mid
        else:
            lo = mid + 1
    return lo


def bisect_left(a, x, lo=0, hi=None, *, key=None):
    if type(a) is list and hi is None and lo == 0 and type(lo) is int:
        hi = len(a)
    else:
        lo, hi = _bounds(a, lo, hi)
    while lo < hi:
        mid = (lo + hi) // 2
        if (a[mid] if key is None else key(a[mid])) < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def insort_right(a, x, lo=0, hi=None, *, key=None):
    i = bisect_right(a, x if key is None else key(x), lo, hi, key=key)
    a.insert(i, x)


def insort_left(a, x, lo=0, hi=None, *, key=None):
    i = bisect_left(a, x if key is None else key(x), lo, hi, key=key)
    a.insert(i, x)


bisect = bisect_right
insort = insort_right

# These are C functions in CPython: stored on a class they do not become methods.
for _f in (bisect_right, bisect_left, insort_right, insort_left):
    _viper.nobind(_f)
