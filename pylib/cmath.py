"""Complex functions, with the algorithms of the C module."""
import math as _m
from math import atan2, copysign, cos as _cosf, cosh as _cosh, e, exp as _exp, inf, isfinite as _fin, isinf as _inf, isnan as _nan, ldexp, nan, pi, sin as _sinf, sinh as _sinh, tau

from _viper import hypot

infj, nanj = complex(0.0, inf), complex(0.0, nan)
_LARGE = 4.49423283715579e+307
_SQRT_LARGE, _LOG_LARGE, _MIN = _m.sqrt(_LARGE), _m.log(_LARGE), 2.2250738585072014e-308
_LN2 = _m.log(2.0)
# Results when a part is infinite or NaN, for parts of kind -inf, <0, -0, 0, >0, inf, nan. None: ValueError. 0: not special.
_SPECIAL = {
    'sqrt': ((inf, -inf), (0.0, -inf), (0.0, -inf), (0.0, inf), (0.0, inf), (inf, inf), (nan, inf), (inf, -inf), 0, 0, 0, 0, (inf, inf), (nan, nan), (inf, -inf), 0, 0, 0, 0, (inf, inf), (nan, nan), (inf, -inf), 0, 0, 0, 0, (inf, inf), (nan, nan), (inf, -inf), 0, 0, 0, 0, (inf, inf), (nan, nan), (inf, -inf), (inf, -0.0), (inf, -0.0), (inf, 0.0), (inf, 0.0), (inf, inf), (inf, nan), (inf, -inf), (nan, nan), (nan, nan), (nan, nan), (nan, nan), (inf, inf), (nan, nan)),
    'acos': ((2.356194490192345, inf), (3.141592653589793, inf), (3.141592653589793, inf), (3.141592653589793, -inf), (3.141592653589793, -inf), (2.356194490192345, -inf), (nan, inf), (1.5707963267948966, inf), 0, 0, 0, 0, (1.5707963267948966, -inf), (nan, nan), (1.5707963267948966, inf), 0, 0, 0, 0, (1.5707963267948966, -inf), (1.5707963267948966, nan), (1.5707963267948966, inf), 0, 0, 0, 0, (1.5707963267948966, -inf), (1.5707963267948966, nan), (1.5707963267948966, inf), 0, 0, 0, 0, (1.5707963267948966, -inf), (nan, nan), (0.7853981633974483, inf), (0.0, inf), (0.0, inf), (0.0, -inf), (0.0, -inf), (0.7853981633974483, -inf), (nan, inf), (nan, inf), (nan, nan), (nan, nan), (nan, nan), (nan, nan), (nan, -inf), (nan, nan)),
    'acosh': ((inf, -2.356194490192345), (inf, -3.141592653589793), (inf, -3.141592653589793), (inf, 3.141592653589793), (inf, 3.141592653589793), (inf, 2.356194490192345), (inf, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -0.7853981633974483), (inf, -0.0), (inf, -0.0), (inf, 0.0), (inf, 0.0), (inf, 0.7853981633974483), (inf, nan), (inf, nan), (nan, nan), (nan, nan), (nan, nan), (nan, nan), (inf, nan), (nan, nan)),
    'asinh': ((-inf, -0.7853981633974483), (-inf, -0.0), (-inf, -0.0), (-inf, 0.0), (-inf, 0.0), (-inf, 0.7853981633974483), (-inf, nan), (-inf, -1.5707963267948966), 0, 0, 0, 0, (-inf, 1.5707963267948966), (nan, nan), (-inf, -1.5707963267948966), 0, 0, 0, 0, (-inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -0.7853981633974483), (inf, -0.0), (inf, -0.0), (inf, 0.0), (inf, 0.0), (inf, 0.7853981633974483), (inf, nan), (inf, nan), (nan, nan), (nan, -0.0), (nan, 0.0), (nan, nan), (inf, nan), (nan, nan)),
    'atanh': ((-0.0, -1.5707963267948966), (-0.0, -1.5707963267948966), (-0.0, -1.5707963267948966), (-0.0, 1.5707963267948966), (-0.0, 1.5707963267948966), (-0.0, 1.5707963267948966), (-0.0, nan), (-0.0, -1.5707963267948966), 0, 0, 0, 0, (-0.0, 1.5707963267948966), (nan, nan), (-0.0, -1.5707963267948966), 0, 0, 0, 0, (-0.0, 1.5707963267948966), (-0.0, nan), (0.0, -1.5707963267948966), 0, 0, 0, 0, (0.0, 1.5707963267948966), (0.0, nan), (0.0, -1.5707963267948966), 0, 0, 0, 0, (0.0, 1.5707963267948966), (nan, nan), (0.0, -1.5707963267948966), (0.0, -1.5707963267948966), (0.0, -1.5707963267948966), (0.0, 1.5707963267948966), (0.0, 1.5707963267948966), (0.0, 1.5707963267948966), (0.0, nan), (0.0, -1.5707963267948966), (nan, nan), (nan, nan), (nan, nan), (nan, nan), (0.0, 1.5707963267948966), (nan, nan)),
    'cosh': (None, (inf, inf), (inf, 0.0), (inf, -0.0), (inf, -inf), None, (inf, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, 0.0), None, 0, 0, 0, 0, None, (nan, 0.0), None, 0, 0, 0, 0, None, (nan, nan), None, (inf, -inf), (inf, -0.0), (inf, 0.0), (inf, inf), None, (inf, nan), (nan, nan), (nan, nan), (nan, 0.0), (nan, 0.0), (nan, nan), (nan, nan), (nan, nan)),
    'sinh': (None, (-inf, -inf), (-inf, -0.0), (-inf, 0.0), (-inf, inf), None, (inf, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (0.0, nan), None, 0, 0, 0, 0, None, (0.0, nan), None, 0, 0, 0, 0, None, (nan, nan), None, (inf, -inf), (inf, -0.0), (inf, 0.0), (inf, inf), None, (inf, nan), (nan, nan), (nan, nan), (nan, -0.0), (nan, 0.0), (nan, nan), (nan, nan), (nan, nan)),
    'tanh': ((-1.0, 0.0), (-1.0, -0.0), (-1.0, -0.0), (-1.0, 0.0), (-1.0, 0.0), (-1.0, 0.0), (-1.0, 0.0), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), (1.0, 0.0), (1.0, -0.0), (1.0, -0.0), (1.0, 0.0), (1.0, 0.0), (1.0, 0.0), (1.0, 0.0), (nan, nan), (nan, nan), (nan, -0.0), (nan, 0.0), (nan, nan), (nan, nan), (nan, nan)),
    'exp': ((0.0, 0.0), (0.0, -0.0), (0.0, -0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), None, 0, 0, 0, 0, None, (nan, nan), None, (inf, -inf), (inf, -0.0), (inf, 0.0), (inf, inf), None, (inf, nan), (nan, nan), (nan, nan), (nan, -0.0), (nan, 0.0), (nan, nan), (nan, nan), (nan, nan)),
    'log': ((inf, -2.356194490192345), (inf, -3.141592653589793), (inf, -3.141592653589793), (inf, 3.141592653589793), (inf, 3.141592653589793), (inf, 2.356194490192345), (inf, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -1.5707963267948966), 0, 0, 0, 0, (inf, 1.5707963267948966), (nan, nan), (inf, -0.7853981633974483), (inf, -0.0), (inf, -0.0), (inf, 0.0), (inf, 0.0), (inf, 0.7853981633974483), (inf, nan), (inf, nan), (nan, nan), (nan, nan), (nan, nan), (nan, nan), (inf, nan), (nan, nan)),
    'rect': (None, (-inf, inf), (-inf, 0.0), (-inf, -0.0), (-inf, -inf), None, (inf, nan), None, 0, 0, 0, 0, None, (nan, nan), (0.0, 0.0), 0, 0, 0, 0, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), 0, 0, 0, 0, (0.0, 0.0), (0.0, 0.0), None, 0, 0, 0, 0, None, (nan, nan), None, (inf, -inf), (inf, -0.0), (inf, 0.0), (inf, inf), None, (inf, nan), (nan, nan), (nan, nan), (nan, 0.0), (nan, 0.0), (nan, nan), (nan, nan), (nan, nan)),
}


def _kind(x):
    if x != x:
        return 6
    if x == 0:
        return 2 if copysign(1.0, x) < 0 else 3
    return (0 if x == -inf else 1) if x < 0 else 5 if x == inf else 4


def _special(name, x, y):
    r = _SPECIAL[name][_kind(x) * 7 + _kind(y)]
    if r is None:
        raise ValueError("math domain error")
    return complex(*r)


def _number(z):
    if type(z) is not float and type(z) is not int and not hasattr(type(z), "__float__") and not hasattr(type(z), "__index__"):
        raise TypeError(f"must be real number, not {type(z).__name__}")


def _parts(z):
    if type(z) is not complex:
        if not hasattr(type(z), "__complex__"):
            _number(z)
        z = complex(z)
    return z.real, z.imag


def _ok(re, im):
    if _inf(re) or _inf(im):
        raise OverflowError("math range error")
    return complex(re, im)


def sqrt(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        return _special("sqrt", x, y)
    if x == 0 and y == 0:
        return complex(0.0, y)
    ax, ay = abs(x), abs(y)
    if ax < _MIN and ay < _MIN:
        ax = ldexp(ax, 53)
        s = ldexp(_m.sqrt(ax + hypot(ax, ldexp(ay, 53))), -27)
    else:
        ax /= 8.0
        s = 2.0 * _m.sqrt(ax + hypot(ax, ay / 8.0))
    d = ay / (2.0 * s)
    return complex(s, copysign(d, y)) if x >= 0 else complex(d, copysign(s, y))


def _log(x, y):
    ax, ay = abs(x), abs(y)
    if ax > _LARGE or ay > _LARGE:
        r = _m.log(hypot(ax / 2.0, ay / 2.0)) + _LN2
    elif ax < _MIN and ay < _MIN:
        if ax == 0 and ay == 0:
            raise ValueError("math domain error")
        r = _m.log(hypot(ldexp(ax, 53), ldexp(ay, 53))) - 53 * _LN2
    else:
        h = hypot(ax, ay)
        if 0.71 <= h <= 1.73:
            am, an = (ax, ay) if ax > ay else (ay, ax)
            r = _m.log1p((am - 1) * (am + 1) + an * an) / 2.0
        else:
            r = _m.log(h)
    return complex(r, atan2(y, x))


_none = object()


def log(z, base=_none, /):
    x, y = _parts(z)
    if base is _none:
        return _log(x, y) if _fin(x) and _fin(y) else _special("log", x, y)
    b = _parts(base)
    r = complex(-inf, 0.0) if x == 0 and y == 0 else _log(x, y) if _fin(x) and _fin(y) else _special("log", x, y)        # only the base must have a logarithm
    b = _log(*b) if _fin(b[0]) and _fin(b[1]) else _special("log", *b)
    if b == 0:
        raise ValueError("math domain error")
    return r / b


def log10(z, /):
    r, ln10 = log(z), _m.log(10.0)
    return complex(r.real / ln10, r.imag / ln10)


def exp(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        if _inf(x) and _fin(y) and y != 0:
            v = inf if x > 0 else 0.0
            return complex(copysign(v, _cosf(y)), copysign(v, _sinf(y)))
        return _special("exp", x, y)
    if x > _LOG_LARGE:
        l = _exp(x - 1.0)
        return _ok(l * _cosf(y) * e, l * _sinf(y) * e)
    l = _exp(x)
    return _ok(l * _cosf(y), l * _sinf(y))


def cosh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        if _inf(x) and _fin(y) and y != 0:
            s = copysign(inf, _sinf(y))
            return complex(copysign(inf, _cosf(y)), s if x > 0 else -s)
        return _special("cosh", x, y)
    if abs(x) > _LOG_LARGE:
        a = x - copysign(1.0, x)
        return _ok(_cosf(y) * _cosh(a) * e, _sinf(y) * _sinh(a) * e)
    return _ok(_cosf(y) * _cosh(x), _sinf(y) * _sinh(x))


def sinh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        if _inf(x) and _fin(y) and y != 0:
            c = copysign(inf, _cosf(y))
            return complex(c if x > 0 else -c, copysign(inf, _sinf(y)))
        return _special("sinh", x, y)
    if abs(x) > _LOG_LARGE:
        a = x - copysign(1.0, x)
        return _ok(_cosf(y) * _sinh(a) * e, _sinf(y) * _cosh(a) * e)
    return _ok(_cosf(y) * _sinh(x), _sinf(y) * _cosh(x))


def tanh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        if _inf(x) and _fin(y) and y != 0:
            return complex(1.0 if x > 0 else -1.0, copysign(0.0, 2.0 * _sinf(y) * _cosf(y)))
        return _special("tanh", x, y)
    if abs(x) > _LOG_LARGE:
        return complex(copysign(1.0, x), 4.0 * _sinf(y) * _cosf(y) * _exp(-2.0 * abs(x)))
    tx, ty, cx = _m.tanh(x), _m.tan(y), 1.0 / _cosh(x)
    d = 1.0 + (tx * ty) * (tx * ty)
    return complex(tx * (1.0 + ty * ty) / d, ((ty / d) * cx) * cx)


def cos(z, /):
    x, y = _parts(z)
    return cosh(complex(-y, x))


def _turn(f, z):
    """sin, tan, asin and atan through the hyperbolic function of i*z."""
    x, y = _parts(z)
    r = f(complex(-y, x))
    return complex(r.imag, -r.real)


def _big(x, y): return _m.log(hypot(x / 2.0, y / 2.0)) + 2 * _LN2


def acos(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        return _special("acos", x, y)
    if abs(x) > _LARGE or abs(y) > _LARGE:
        return complex(atan2(abs(y), x), -copysign(_big(x, y), y) if x < 0 else copysign(_big(x, y), -y))
    a, b = sqrt(complex(1.0 - x, -y)), sqrt(complex(1.0 + x, y))
    return complex(2.0 * atan2(a.real, b.real), _m.asinh(b.real * a.imag - b.imag * a.real))


def acosh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        return _special("acosh", x, y)
    if abs(x) > _LARGE or abs(y) > _LARGE:
        return complex(_big(x, y), atan2(y, x))
    a, b = sqrt(complex(x - 1.0, y)), sqrt(complex(x + 1.0, y))
    return complex(_m.asinh(a.real * b.real + a.imag * b.imag), 2.0 * atan2(a.imag, b.real))


def asinh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        return _special("asinh", x, y)
    if abs(x) > _LARGE or abs(y) > _LARGE:
        return complex(copysign(_big(x, y), x) if y >= 0 else -copysign(_big(x, y), -x), atan2(y, abs(x)))
    a, b = sqrt(complex(1.0 + y, -x)), sqrt(complex(1.0 - y, x))
    return complex(_m.asinh(a.real * b.imag - b.real * a.imag), atan2(y, a.real * b.real - a.imag * b.imag))


def atanh(z, /):
    x, y = _parts(z)
    if not (_fin(x) and _fin(y)):
        return _special("atanh", x, y)
    if copysign(1.0, x) < 0:
        return -atanh(complex(-x, -y))
    ay = abs(y)
    if x > _SQRT_LARGE or ay > _SQRT_LARGE:
        h = hypot(x / 2.0, y / 2.0)
        return complex(x / 4.0 / h / h, -copysign(pi / 2, -y))
    if x == 1.0 and ay < 1.4916681462400413e-154:
        if ay == 0:
            raise ValueError("math domain error")
        return complex(-_m.log(_m.sqrt(ay) / _m.sqrt(hypot(ay, 2.0))), copysign(atan2(2.0, -ay) / 2, y))
    return complex(_m.log1p(4.0 * x / ((1 - x) * (1 - x) + ay * ay)) / 4.0, -atan2(-2.0 * y, (1 - x) * (1 + x) - ay * ay) / 2.0)


def sin(z, /): return _turn(sinh, z)
def tan(z, /): return _turn(tanh, z)
def asin(z, /): return _turn(asinh, z)
def atan(z, /): return _turn(atanh, z)


def phase(z, /):
    x, y = _parts(z)
    return atan2(y, x)


def polar(z, /):
    z = complex(*_parts(z))
    z = complex(z)
    r = hypot(z.real, z.imag)
    if _inf(r) and _fin(z.real) and _fin(z.imag):
        raise OverflowError("math range error")
    return r, atan2(z.imag, z.real)


def rect(r, phi, /):
    _number(r)
    _number(phi)
    r, phi = float(r), float(phi)
    if not (_fin(r) and _fin(phi)):
        if _inf(r) and _fin(phi) and phi != 0:
            c, s = copysign(inf, _cosf(phi)), copysign(inf, _sinf(phi))
            return complex(c, s) if r > 0 else complex(-c, -s)
        return _special("rect", r, phi)
    return complex(r, r * phi) if phi == 0 else complex(r * _cosf(phi), r * _sinf(phi))


def isfinite(z, /): return all(map(_fin, _parts(z)))
def isnan(z, /): return any(map(_nan, _parts(z)))
def isinf(z, /): return any(map(_inf, _parts(z)))


def isclose(a, b, *, rel_tol=1e-09, abs_tol=0.0):
    a, b = complex(*_parts(a)), complex(*_parts(b))
    if rel_tol < 0 or abs_tol < 0:
        raise ValueError("tolerances must be non-negative")
    if a == b:
        return True
    if isinf(a) or isinf(b):
        return False
    d = abs(a - b)
    return d <= rel_tol * abs(b) or d <= rel_tol * abs(a) or d <= abs_tol
