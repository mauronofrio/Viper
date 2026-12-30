"""The assertions of numpy.testing."""
import contextlib
import operator
import unittest
import warnings

import numpy as np

__all__ = ["assert_", "assert_equal", "assert_almost_equal", "assert_approx_equal", "assert_array_equal", "assert_array_almost_equal", "assert_array_less",
           "assert_allclose", "assert_raises", "assert_raises_regex", "assert_no_warnings", "assert_warns", "build_err_msg"]

_case = unittest.TestCase()


def __getattr__(name):
    raise AttributeError(f"module 'numpy.testing' has no attribute {name!r} in Viper")


def assert_(val, msg=""):
    if not val:
        raise AssertionError(msg() if callable(msg) else msg)


def build_err_msg(arrays, err_msg, header="Items are not equal:", verbose=True, names=("ACTUAL", "DESIRED"), precision=8):
    lines, err_msg = ["\n" + header], str(err_msg)
    if err_msg and "\n" not in err_msg and len(err_msg) < 79 - len(header):
        lines[0] += " " + err_msg
    elif err_msg:
        lines.append(err_msg)
    for name, a in zip(names, arrays) if verbose else ():
        try:
            text = np.array_repr(a, precision=precision) if isinstance(a, np.ndarray) else repr(a)
        except Exception as e:
            text = f"[repr failed for <{type(a).__name__}>: {e}]"
        if text.count("\n") > 3:
            text = "\n".join(text.splitlines()[:3]) + "..."
        lines.append(f" {name}: {text}")
    return "\n".join(lines)


def _compare(compare, x, y, err_msg="", verbose=True, header="", precision=6, equal_nan=True, equal_inf=True, strict=False, names=("ACTUAL", "DESIRED")):
    x, y = np.asanyarray(x), np.asanyarray(y)
    whole = [x, y]

    def fail(more):
        raise AssertionError(build_err_msg(whole, str(err_msg) + more, verbose=verbose, header=header, names=names, precision=precision))

    if x.shape != y.shape and (strict or x.shape != () and y.shape != ()):
        fail(f"\n(shapes {x.shape}, {y.shape} mismatch)")
    if strict and x.dtype != y.dtype:
        fail(f"\n(dtypes {x.dtype}, {y.dtype} mismatch)")
    special = np.False_                                 # the places with nan or infinity in both
    if x.dtype.kind in "biuf" and y.dtype.kind in "biuf":
        tests = [("nan", np.isnan)] if equal_nan else []
        if equal_inf:
            tests += [("+inf", lambda v: v == np.inf), ("-inf", lambda v: v == -np.inf)]
        for name, test in tests:
            a, b = test(x), test(y)
            if not np.all(a == b):
                fail(f"\n{name} location mismatch:")
            special = special | (np.bool_(a) if np.ndim(a) == 0 else np.bool_(b) if np.ndim(b) == 0 else b)
    if np.ndim(special):
        x, y = x[~special] if x.ndim else x, y[~special] if y.ndim else y
        if not x.size or not y.size:
            return
    elif special:
        return
    good = compare(x, y)
    if np.all(good):
        return
    bad = np.logical_not(good)
    n, total = int(np.sum(bad)), np.size(special) if np.ndim(special) else np.size(good)
    lines = [f"Mismatched elements: {n} / {total} ({100 * n / total:.3g}%)"]
    with np.errstate(all="ignore"), contextlib.suppress(TypeError):
        error = abs(x - y)
        if x.dtype.kind == "u":
            error = np.minimum(error, abs(y - x))
        shown = str if error.dtype.kind == "O" else np.array2string
        lines.append("Max absolute difference among violations: " + shown(np.max(error[bad])))
        there = np.logical_and(bad, y != 0)
        if np.any(there):
            worst = np.max(error[there] / abs(np.broadcast_to(y, error.shape)[there]))
        else:
            worst = np.array(np.inf)
        lines.append("Max relative difference among violations: " + shown(worst))
    fail("\n" + "\n".join(lines))


def assert_array_equal(actual, desired, err_msg="", verbose=True, *, strict=False):
    _compare(operator.eq, actual, desired, err_msg, verbose, "Arrays are not equal", strict=strict)


def assert_array_less(x, y, err_msg="", verbose=True, *, strict=False):
    _compare(operator.lt, x, y, err_msg, verbose, "Arrays are not strictly ordered `x < y`", equal_inf=False, strict=strict, names=("x", "y"))


def assert_allclose(actual, desired, rtol=1e-7, atol=0, equal_nan=True, err_msg="", verbose=True, *, strict=False):
    _compare(lambda x, y: np.isclose(x, y, rtol=rtol, atol=atol, equal_nan=equal_nan), actual, desired, err_msg, verbose,
             f"Not equal to tolerance rtol={rtol:g}, atol={atol:g}", equal_nan=equal_nan, strict=strict)


def assert_array_almost_equal(actual, desired, decimal=6, err_msg="", verbose=True):
    def close(x, y):
        z = abs(x - np.asanyarray(y, np.result_type(y, 1.0)))
        return (z if z.dtype.kind != "O" else z.astype(np.float64)) < 1.5 * 10.0 ** -decimal
    _compare(close, actual, desired, err_msg, verbose, f"Arrays are not almost equal to {decimal} decimals", decimal)


def assert_almost_equal(actual, desired, decimal=7, err_msg="", verbose=True):
    if isinstance(actual, (np.ndarray, tuple, list)) or isinstance(desired, (np.ndarray, tuple, list)):
        return assert_array_almost_equal(actual, desired, decimal, err_msg)
    ok = None
    with contextlib.suppress(NotImplementedError, TypeError):
        if not (np.isfinite(desired) and np.isfinite(actual)):
            ok = bool(np.isnan(desired) and np.isnan(actual)) if np.isnan(desired) or np.isnan(actual) else bool(desired == actual)
    if not (abs(desired - actual) < 1.5 * 10.0 ** -decimal if ok is None else ok):
        raise AssertionError(build_err_msg([actual, desired], err_msg, verbose=verbose, header=f"Arrays are not almost equal to {decimal} decimals"))


def assert_approx_equal(actual, desired, significant=7, err_msg="", verbose=True):
    actual, desired = float(actual), float(desired)
    if desired == actual:
        return
    with np.errstate(invalid="ignore"):
        scale = 0.5 * (abs(desired) + abs(actual))
        scale = float(np.power(10, np.floor(np.log10(scale))))
    a, b = (actual / scale, desired / scale) if scale else (0.0, 0.0)
    if np.isfinite(desired) and np.isfinite(actual):
        ok = abs(b - a) < 10.0 ** -(significant - 1)
    else:
        ok = np.isnan(desired) and np.isnan(actual)
    if not ok:
        raise AssertionError(build_err_msg([actual, desired], err_msg, header=f"Items are not equal to {significant} significant digits:", verbose=verbose))


def assert_equal(actual, desired, err_msg="", verbose=True, *, strict=False):
    if isinstance(desired, dict):
        if not isinstance(actual, dict):
            raise AssertionError(repr(type(actual)))
        assert_equal(len(actual), len(desired), err_msg, verbose)
        for k in desired:
            if k not in actual:
                raise AssertionError(repr(k))
            assert_equal(actual[k], desired[k], f"key={k!r}\n{err_msg}", verbose)
        return
    if isinstance(desired, (list, tuple)) and isinstance(actual, (list, tuple)):
        assert_equal(len(actual), len(desired), err_msg, verbose)
        for k in range(len(desired)):
            assert_equal(actual[k], desired[k], f"item={k!r}\n{err_msg}", verbose)
        return
    if isinstance(actual, np.ndarray) or isinstance(desired, np.ndarray):
        return assert_array_equal(actual, desired, err_msg, verbose, strict=strict)
    ok = np.isscalar(desired) == np.isscalar(actual)
    if ok:
        with contextlib.suppress(TypeError, ValueError, NotImplementedError):
            if np.isnan(desired) and np.isnan(actual):
                return
            if desired == 0 and actual == 0:
                ok = bool(np.signbit(desired) == np.signbit(actual))
    if not (ok and desired == actual):
        raise AssertionError(build_err_msg([actual, desired], err_msg, verbose=verbose))


def assert_raises(*args, **kwargs): return _case.assertRaises(*args, **kwargs)
def assert_raises_regex(exception_class, expected_regexp, *args, **kwargs): return _case.assertRaisesRegex(exception_class, expected_regexp, *args, **kwargs)


@contextlib.contextmanager
def _quiet(name):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        yield
        if seen:
            raise AssertionError(f"Got warnings{'' if name is None else ' when calling ' + name}: {seen}")


def assert_no_warnings(*args, **kwargs):
    if not args:
        return _quiet(None)
    with _quiet(args[0].__name__):
        return args[0](*args[1:], **kwargs)


def assert_warns(warning_class, *args, **kwargs):
    if not args:
        return _case.assertWarns(warning_class)
    with _case.assertWarns(warning_class):
        return args[0](*args[1:], **kwargs)
