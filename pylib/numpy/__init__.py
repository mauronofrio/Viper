"""numpy for compiled programs: a native engine (runtime/ext_nd.cpp) behind numpy's interface.

It covers the real numeric types, strings and objects. Complex numbers, dates and structured types are missing.
"""
import builtins
import math
import sys
import warnings

import _nd
from numpy.exceptions import AxisError, UFuncTypeError

__version__ = "2.3.0"
newaxis = None
pi, e, euler_gamma = 3.141592653589793, 2.718281828459045, 0.5772156649015329
inf, nan = float("inf"), float("nan")
little_endian = sys.byteorder == "little"


def __getattr__(name):
    if name == "testing":
        return __import__("numpy.testing", fromlist=["*"])      # part of the program only if it is named
    raise AttributeError(f"module 'numpy' has no attribute {name!r} in Viper")


# ---- types ----
(_B1, _I1, _I2, _I4, _I8, _U1, _U2, _U4, _U8, _F2, _F4, _F8, _OB, _US, _SS) = range(15)
_NAMES = ["bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16", "float32", "float64", "object", "str", "bytes"]
_SIZES = [1, 1, 2, 4, 8, 1, 2, 4, 8, 2, 4, 8, 8, 0, 0]


def _scalar_method(name):
    def f(self, *a, **k): return getattr(asarray(self), name)(*a, **k)
    f.__name__ = name
    return f


class generic:
    ndim, size, shape, strides = 0, 1, (), ()

    def __new__(cls, *a):
        if cls not in _codes:
            raise TypeError(f"cannot create '{cls.__module__}.{cls.__name__}' instances")
        x = a[0] if a else 0
        if isinstance(x, (list, tuple, ndarray)):
            return _nd.unbox(asarray(x).astype(cls))
        return _nd.scalar(_codes[cls], x)

    def __init__(self, *a): pass

    @property
    def dtype(self): return dtype(type(self))
    @property
    def itemsize(self): return self.dtype.itemsize
    @property
    def nbytes(self): return self.dtype.itemsize
    @property
    def T(self): return self
    @property
    def real(self): return self
    @property
    def imag(self): return type(self)(0)
    @property
    def flat(self): return asarray(self).flat
    @property
    def base(self): return None

    def item(self, *a): return asarray(self).tolist()
    def tolist(self): return asarray(self).tolist()
    def __hash__(self): return hash(asarray(self).tolist())
    def __bool__(self): return bool(asarray(self).tolist())
    def __array__(self, dtype=None, copy=None): return array(self, dtype)
    def __getitem__(self, k): return asarray(self)[k]
    def __copy__(self): return self
    def __deepcopy__(self, memo): return self

    __eq__, __ne__, __lt__, __le__, __gt__, __ge__ = _nd.s__eq__, _nd.s__ne__, _nd.s__lt__, _nd.s__le__, _nd.s__gt__, _nd.s__ge__
    __add__, __radd__, __sub__, __rsub__, __mul__, __rmul__ = _nd.s__add__, _nd.s__radd__, _nd.s__sub__, _nd.s__rsub__, _nd.s__mul__, _nd.s__rmul__
    __truediv__, __rtruediv__, __floordiv__, __rfloordiv__ = _nd.s__truediv__, _nd.s__rtruediv__, _nd.s__floordiv__, _nd.s__rfloordiv__
    __mod__, __rmod__, __pow__, __rpow__ = _nd.s__mod__, _nd.s__rmod__, _nd.s__pow__, _nd.s__rpow__
    __and__, __rand__, __or__, __ror__, __xor__, __rxor__ = _nd.s__and__, _nd.s__rand__, _nd.s__or__, _nd.s__ror__, _nd.s__xor__, _nd.s__rxor__
    __lshift__, __rlshift__, __rshift__, __rrshift__ = _nd.s__lshift__, _nd.s__rlshift__, _nd.s__rshift__, _nd.s__rrshift__

    def __divmod__(self, o): return self // o, self % o
    def __rdivmod__(self, o): return o // self, o % self
    def __neg__(self): return negative(self)
    def __pos__(self): return positive(self)
    def __abs__(self): return absolute(self)
    def __invert__(self): return invert(self)
    def __int__(self): return int(asarray(self).tolist())
    def __float__(self): return float(asarray(self).tolist())
    def __format__(self, spec): return format(asarray(self).tolist(), spec) if spec else str(self)
    def __repr__(self): return f"np.{type(self).__name__}({self})"
    def __str__(self): return str(asarray(self).tolist())

    def __round__(self, n=None):
        return builtins.round(asarray(self).tolist()) if n is None else round(self, n)


for _n in ("all", "any", "argmax", "argmin", "astype", "clip", "conj", "conjugate", "copy", "cumprod", "cumsum", "flatten", "max", "mean", "min",
           "prod", "ravel", "repeat", "reshape", "round", "squeeze", "std", "sum", "tobytes", "transpose", "var", "view"):
    setattr(generic, _n, _scalar_method(_n))


class number(generic): pass
class integer(number):
    def __index__(self): return asarray(self).tolist()
    def bit_count(self): return self.__index__().bit_count()
    def is_integer(self): return True
    @property
    def numerator(self): return self
    @property
    def denominator(self): return 1
class signedinteger(integer): pass
class unsignedinteger(integer): pass
class inexact(number): pass


class floating(inexact):
    def __str__(self): return _scalar_text(self)
    def __repr__(self):
        s = _scalar_text(self)
        return f"np.{type(self).__name__}({s})"
    def is_integer(self): return float(self).is_integer()
    def as_integer_ratio(self): return float(self).as_integer_ratio()
    def hex(self): return float(self).hex()


class complexfloating(inexact): pass
class flexible(generic): pass


class _Date(generic):                # nothing is of these types: enough for who asks whether something is
    def __new__(cls, *args, **kwargs):
        raise NotImplementedError(f"Viper's numpy does not have {cls.__name__}")


class datetime64(_Date): pass
class timedelta64(_Date): pass


class character(flexible): pass


class bool_(generic):
    def __repr__(self): return f"np.{bool(self)}_"
    def __index__(self): raise TypeError("'numpy.bool' object cannot be interpreted as an integer")


class int8(signedinteger): pass
class int16(signedinteger): pass
class int32(signedinteger): pass
class int64(signedinteger): pass
class uint8(unsignedinteger): pass
class uint16(unsignedinteger): pass
class uint32(unsignedinteger): pass
class uint64(unsignedinteger): pass
class float16(floating): pass
class float32(floating): pass
class float64(floating, float): pass


class object_(generic):
    def __new__(cls, x=None): return x


class str_(str, character):
    def __new__(cls, x=""): return _nd.scalar(_US, str(x))
    def __repr__(self): return f"np.str_({str.__repr__(self)})"
    def __str__(self): return asarray(self).tolist()
    def __format__(self, spec): return format(asarray(self).tolist(), spec)
    def __hash__(self): return hash(asarray(self).tolist())
    def __eq__(self, o): return bool_(asarray(self).tolist() == o) if isinstance(o, str) else NotImplemented
    def __ne__(self, o): return bool_(asarray(self).tolist() != o) if isinstance(o, str) else NotImplemented
    def __lt__(self, o): return asarray(self).tolist() < o
    def __gt__(self, o): return asarray(self).tolist() > o
    def __le__(self, o): return asarray(self).tolist() <= o
    def __ge__(self, o): return asarray(self).tolist() >= o
    def __add__(self, o): return asarray(self).tolist() + o
    def __radd__(self, o): return o + asarray(self).tolist()
    def __mul__(self, o): return asarray(self).tolist() * o
    def __mod__(self, o): return asarray(self).tolist() % o
    def __getitem__(self, k): return asarray(self).tolist()[k]
    def __bool__(self): return bool(asarray(self).tolist())


class bytes_(bytes, character):
    def __new__(cls, x=b""): return _nd.scalar(_SS, x)
    def __repr__(self): return f"np.bytes_({asarray(self).tolist()!r})"
    def __str__(self): return str(asarray(self).tolist())
    def __hash__(self): return hash(asarray(self).tolist())
    def __eq__(self, o): return bool_(asarray(self).tolist() == o) if isinstance(o, bytes) else NotImplemented
    def __ne__(self, o): return bool_(asarray(self).tolist() != o) if isinstance(o, bytes) else NotImplemented
    def __getitem__(self, k): return asarray(self).tolist()[k]
    def __add__(self, o): return asarray(self).tolist() + o


bool_.__name__ = bool_.__qualname__ = "bool"
_TYPES = [bool_, int8, int16, int32, int64, uint8, uint16, uint32, uint64, float16, float32, float64, object_, str_, bytes_]
_codes = {t: i for i, t in enumerate(_TYPES)}
for _t in [generic, number, integer, signedinteger, unsignedinteger, inexact, floating, complexfloating, flexible, character] + _TYPES:
    _t.__module__ = "numpy"
byte, short, intc, int_, longlong, intp = int8, int16, int32, int64, int64, int64
ubyte, ushort, uintc, uint, ulonglong, uintp = uint8, uint16, uint32, uint64, uint64, uint64
half, single, double = float16, float32, float64
longdouble = float64       # as on Windows, where they have the same size
long, ulong = (int32, uint32) if sys.platform == "win32" else (int64, uint64)
_ALIASES = {"int": _I8, "float": _F8, "uint": _U8, "intp": _I8, "intc": _I4, "double": _F8, "single": _F4, "half": _F2, "long": _codes[long], "O": _OB, "?": _B1,
            "b": _I1, "h": _I2, "i": _I4, "l": _codes[long], "q": _I8, "p": _I8, "B": _U1, "H": _U2, "I": _U4, "L": _codes[ulong], "Q": _U8, "P": _U8, "e": _F2, "f": _F4, "d": _F8,
            "b1": _B1, "i1": _I1, "i2": _I2, "i4": _I4, "i8": _I8, "u1": _U1, "u2": _U2, "u4": _U4, "u8": _U8, "f2": _F2, "f4": _F4, "f8": _F8, "byte": _I1, "short": _I2, "ubyte": _U1,
            "ushort": _U2, "uintc": _U4, "uintp": _U8, "longlong": _I8, "ulonglong": _U8, "U": _US, "S": _SS, "bool_": _B1, "str_": _US, "bytes_": _SS, "unicode": _US, "object_": _OB, "a": _SS}
_PY = {bool: _B1, int: _I8, float: _F8, object: _OB, str: _US, bytes: _SS}
_dtypes = {}


class dtype:
    names, fields, subdtype, metadata, isnative, shape, ndim = None, None, None, None, True, (), 0

    def __new__(cls, t=None, align=False, copy=False):
        if isinstance(t, dtype):
            return t
        size = 0
        if t is None:
            c = _F8
        elif isinstance(t, str):
            s = t[1:] if t[:1] in "<=|" and len(t) > 1 else t
            if s in _NAMES:
                c = _NAMES.index(s)
            elif s in _ALIASES:
                c = _ALIASES[s]
            elif s[0] in "USa" and s[1:].isdigit():
                c, size = _ALIASES[s[0]], int(s[1:])
            elif s[:1] in "cFDMmV>" or s.startswith(("complex", "datetime", "timedelta")):
                raise NotImplementedError(f"numpy data type {t!r} is not supported by Viper")
            else:
                raise TypeError(f"data type {t!r} not understood")
        elif isinstance(t, type):
            if t in _codes:
                c = _codes[t]
            elif t in _PY:
                c = _PY[t]
            elif t is floating or t is inexact:
                c = _F8
            elif t is integer or t is signedinteger:
                c = _I8
            elif t is complex or issubclass(t, complexfloating):
                raise NotImplementedError("complex numbers are not supported by Viper's numpy")
            else:
                c = _OB
        elif hasattr(t, "dtype"):
            return t.dtype
        elif isinstance(t, (list, dict)) or isinstance(t, tuple):
            raise NotImplementedError("structured numpy types are not supported by Viper")
        else:
            raise TypeError(f"Cannot interpret '{t!r}' as a data type")
        return _dt(c, size * 4 if c == _US else size)

    @property
    def type(self): return _TYPES[self.num_]
    @property
    def kind(self): return "biiiiuuuufffOUS"[self.num_]
    @property
    def char(self): return self.str[1:2] if self.num_ >= _OB else "?bhlqBHLQefd"[self.num_] if sys.platform == "win32" else "?bhilBHILefd"[self.num_]
    @property
    def alignment(self): return 4 if self.num_ == _US else 1 if self.num_ == _SS else _SIZES[self.num_]
    @property
    def byteorder(self): return "|" if self.itemsize == 1 or self.num_ in (_OB, _SS) else "="
    @property
    def hasobject(self): return self.num_ == _OB
    @property
    def base(self): return self

    @property
    def name(self):
        return _NAMES[self.num_] + (str(self.itemsize * 8) if self.num_ >= _US and self.itemsize else "")

    @property
    def str(self):
        c = self.num_
        if c >= _OB:
            return "|O" if c == _OB else f"<U{self.itemsize // 4}" if c == _US else f"|S{self.itemsize}"
        return ("|" if _SIZES[c] == 1 else "<") + self.kind + builtins.str(_SIZES[c])

    @property
    def num(self): return [0, 1, 3, 7, 9, 2, 4, 8, 10, 23, 11, 12, 17, 19, 18][self.num_]

    def newbyteorder(self, new="S"): raise NotImplementedError("numpy byte orders are not supported by Viper")
    def __str__(self): return self.str if self.num_ >= _US else self.name
    def __repr__(self): return f"dtype({self.str if self.num_ == _US else self.str[1:] if self.num_ >= _OB else self.name!r})"
    def __hash__(self): return hash((self.num_, self.itemsize))

    def __eq__(self, o):
        if o is None:
            return False
        try:
            o = dtype(o)
        except TypeError:
            return False
        return self.num_ == o.num_ and self.itemsize == o.itemsize

    def __ne__(self, o): return not self == o
    def __lt__(self, o): return self != o and can_cast(self, o)
    def __le__(self, o): return can_cast(self, o)
    def __gt__(self, o): return self != o and can_cast(o, self)
    def __ge__(self, o): return can_cast(o, self)


def _dt(c, size=0):
    key = c, size
    d = _dtypes.get(key)
    if d is None:
        d = _dtypes[key] = object.__new__(dtype)
        d.num_, d.itemsize = c, size or _SIZES[c]
    return d


def _code(t):
    """(type code, item size) asked by a dtype argument; -1 to keep the natural one."""
    if t is None:
        return -1, 0
    d = dtype(t)
    return d.num_, d.itemsize if d.num_ >= _US else 0


# ---- arrays ----
class flagsobj:
    def __init__(self, a): self._a = a
    def _bit(self, b): return bool(_nd.info(self._a)[4] & b)
    @property
    def c_contiguous(self): return self._bit(1)
    @property
    def f_contiguous(self): return self._bit(2)
    contiguous = c_contiguous
    @property
    def owndata(self): return self._bit(8)
    @property
    def writeable(self): return self._bit(4)

    @writeable.setter
    def writeable(self, v): self._a.setflags(write=v)

    aligned = True
    def __getitem__(self, k): return getattr(self, {"C": "c_contiguous", "F": "f_contiguous", "W": "writeable", "O": "owndata"}.get(k, k.lower()))
    def __setitem__(self, k, v): setattr(self, {"W": "writeable"}.get(k, k.lower()), v)

    def __repr__(self):
        return (f"  C_CONTIGUOUS : {self.c_contiguous}\n  F_CONTIGUOUS : {self.f_contiguous}\n  OWNDATA : {self.owndata}\n  WRITEABLE : {self.writeable}\n"
                "  ALIGNED : True\n  WRITEBACKIFCOPY : False\n")


class flatiter:
    def __init__(self, a): self.base, self.index = a, 0
    def __iter__(self): return self

    def __next__(self):
        if self.index >= self.base.size:
            raise StopIteration
        x = self.base[unravel_index(self.index, self.base.shape)] if self.base.ndim else self.base[()]
        self.index += 1
        return x

    def __len__(self): return self.base.size
    def __getitem__(self, k): return self.base.ravel()[k]

    def __setitem__(self, k, v):
        idx = arange(self.base.size)[k]
        self.base[unravel_index(idx, self.base.shape)] = asarray(v).ravel() if ndim(v) else v

    def copy(self): return self.base.flatten()
    def __array__(self, dtype=None, copy=None): return self.base.flatten()


def _axis(axis, n):
    if not -n <= axis < n:
        raise AxisError(axis, n)
    return axis % n


def _out(r, out):
    if out is None:
        return _nd.unbox(r)
    out[...] = r
    return out


def _run(op, name, x, axis, dtype=None, out=None, keepdims=False, initial=None, where=None):
    if keepdims is _NoValue:
        keepdims = False
    if type(x) is not ndarray:
        x = asanyarray(x)
    _nd.clear_flags()
    r = _nd.reduce(op, x, axis, None if dtype is None else _code(dtype)[0], keepdims, None if initial is _NoValue else initial, None if where is None or where is True or where is _NoValue else where)
    f = _nd.flags()
    if f and op not in (_MAX, _MIN):
        _after(f, "reduce")
    return _out(r, out)


class _NoValueType:
    def __repr__(self): return "<no value>"


_NoValue = _NoValueType()


class ndarray:
    __array_priority__ = 0.0
    __array_ufunc__ = True

    def __new__(cls, shape, dtype=float, buffer=None, offset=0, strides=None, order=None):
        c, z = _code(dtype)
        if buffer is not None:
            shape = _shape(shape)
            z = z or _SIZES[c]
            if c == _OB:
                raise TypeError("Viper cannot make an object array on top of a buffer")
            need = z
            for x in shape:
                if x < 0:
                    raise ValueError("negative dimensions are not allowed")
                need *= x
            data = bytes(buffer)
            if offset < 0 or offset > len(data) or need > len(data) - offset:
                raise TypeError("buffer is too small for requested array")
            data = data[offset:]
            a = _nd.frombytes(data[:len(data) // z * z], c, z)
            if strides is None:
                strides, k = [], z
                for x in shape[::-1]:
                    strides.insert(0, k)
                    k *= x or 1
            r = _nd.view(a, shape, _shape(strides), 0)
            if isinstance(buffer, bytes):
                r.flags.writeable = False
            return r
        return _nd.make(shape, c, z)

    def __init__(self, *a, **k): pass

    shape = property(_nd.shape)
    ndim = property(_nd.ndim)
    size = property(_nd.size)

    @shape.setter
    def shape(self, s): _nd.set_shape(self, s)
    @property
    def dtype(self):
        c = _nd.code(self)
        return _dt(c, _nd.isz(self) if c >= _US else 0)
    @property
    def itemsize(self): return self.dtype.itemsize
    @property
    def nbytes(self): return self.size * self.dtype.itemsize
    @property
    def strides(self): return _nd.info(self)[3]
    @property
    def base(self): return _nd.info(self)[5]
    @property
    def data(self): return _nd.buffer(self)
    @property
    def __array_interface__(self):
        c = self.flags
        return {"data": (_nd.address(self), not c.writeable), "strides": None if c.c_contiguous else self.strides, "descr": [("", self.dtype.str)],
                "typestr": self.dtype.str, "shape": self.shape, "version": 3}
    @property
    def flags(self): return flagsobj(self)
    @property
    def flat(self): return flatiter(self)
    @flat.setter
    def flat(self, v): flatiter(self)[:] = resize(v, self.size)
    @property
    def T(self): return self if self.ndim < 2 else self.transpose()

    @property
    def mT(self):
        if self.ndim < 2:
            raise ValueError("matrix transpose with ndim < 2 is undefined")
        return self.swapaxes(-1, -2)

    @property
    def real(self): return self
    @property
    def imag(self): return zeros(self.shape, self.dtype)
    @property
    def device(self): return "cpu"

    _axis_error = AxisError
    __getitem__, __setitem__, __len__, tolist = _nd.__getitem__, _nd.__setitem__, _nd.__len__, _nd.tolist
    __eq__, __ne__, __lt__, __le__, __gt__, __ge__ = _nd.__eq__, _nd.__ne__, _nd.__lt__, _nd.__le__, _nd.__gt__, _nd.__ge__
    __add__, __radd__, __iadd__, __sub__, __rsub__, __isub__ = _nd.__add__, _nd.__radd__, _nd.__iadd__, _nd.__sub__, _nd.__rsub__, _nd.__isub__
    __mul__, __rmul__, __imul__, __truediv__, __rtruediv__, __itruediv__ = _nd.__mul__, _nd.__rmul__, _nd.__imul__, _nd.__truediv__, _nd.__rtruediv__, _nd.__itruediv__
    __floordiv__, __rfloordiv__, __ifloordiv__, __mod__, __rmod__, __imod__ = _nd.__floordiv__, _nd.__rfloordiv__, _nd.__ifloordiv__, _nd.__mod__, _nd.__rmod__, _nd.__imod__
    __pow__, __rpow__, __ipow__, __and__, __rand__, __iand__ = _nd.__pow__, _nd.__rpow__, _nd.__ipow__, _nd.__and__, _nd.__rand__, _nd.__iand__
    __or__, __ror__, __ior__, __xor__, __rxor__, __ixor__ = _nd.__or__, _nd.__ror__, _nd.__ior__, _nd.__xor__, _nd.__rxor__, _nd.__ixor__
    __lshift__, __rlshift__, __ilshift__, __rshift__, __rrshift__, __irshift__ = _nd.__lshift__, _nd.__rlshift__, _nd.__ilshift__, _nd.__rshift__, _nd.__rrshift__, _nd.__irshift__
    __hash__ = None

    def __matmul__(self, o): return matmul(self, o)
    def __rmatmul__(self, o): return matmul(o, self)
    def __imatmul__(self, o):
        self[...] = matmul(self, o)
        return self
    def __divmod__(self, o): return self // o, self % o
    def __rdivmod__(self, o): return o // self, o % self
    def __neg__(self): return negative(self)
    def __pos__(self): return positive(self)
    def __abs__(self): return absolute(self)
    def __invert__(self): return invert(self)

    def __iter__(self):
        if not self.ndim:
            raise TypeError("iteration over a 0-d array")
        return (self[i] for i in range(len(self)))

    def __contains__(self, x): return bool((self == x).any())

    def __bool__(self):
        if self.size == 1:
            return bool(self.item())
        if self.size == 0:
            raise ValueError("The truth value of an empty array is ambiguous. Use `array.size > 0` to check that an array is not empty.")
        raise ValueError("The truth value of an array with more than one element is ambiguous. Use a.any() or a.all()")

    def _one(self):
        if self.size != 1:
            raise TypeError("only length-1 arrays can be converted to Python scalars")
        if self.ndim:
            warnings.warn("Conversion of an array with ndim > 0 to a scalar is deprecated, and will error in future. Ensure you extract a single element from your array "
                          "before performing this operation. (Deprecated NumPy 1.25.)", DeprecationWarning, stacklevel=2)
        return self.item()

    def __int__(self): return int(self._one())
    def __float__(self): return float(self._one())

    def __index__(self):
        if self.ndim or self.dtype.kind not in "iu":
            raise TypeError("only integer scalar arrays can be converted to a scalar index")
        return self.item()

    def __str__(self): return array_str(self)
    def __repr__(self): return array_repr(self)

    def __format__(self, spec):
        if not self.ndim:
            return format(self.item(), spec)
        if spec:
            raise TypeError("unsupported format string passed to numpy.ndarray.__format__")
        return str(self)

    def __array__(self, dtype=None, copy=None): return self if dtype is None else self.astype(dtype)
    def __buffer__(self, flags): return _nd.buffer(self)
    def __copy__(self): return self.copy()

    def __deepcopy__(self, memo):
        r = self.copy()
        if self.dtype.kind == "O":
            import copy
            for i in ndindex(*r.shape):
                r[i] = copy.deepcopy(r[i], memo)
        return r

    def item(self, *args):
        if args:
            k = args[0] if len(args) == 1 else args
            return (self.ravel()[k] if isinstance(k, (int, integer)) else self[k]).item()
        if self.size != 1:
            raise ValueError("can only convert an array of size 1 to a Python scalar")
        return self.reshape(()).tolist()

    def astype(self, dtype, order="K", casting="unsafe", subok=True, copy=True):
        c, z = _code(dtype)
        if casting not in ("unsafe",) and not can_cast(self.dtype, dtype, casting):
            raise TypeError(f"Cannot cast array data from {self.dtype!r} to {globals_dtype(dtype)!r} according to the rule '{casting}'")
        if not copy and self.dtype == globals_dtype(dtype):
            return self
        _nd.clear_flags()
        r = _nd.convert(self, c, z)
        f = _nd.flags()
        if f and (c < _F2 or f & 2):
            _after(f, "cast")
        return r

    def view(self, dtype=None, type=None):
        c, z = _code(dtype)
        return self[...] if dtype is None else _nd.retype(self, c, z or _SIZES[c])

    def copy(self, order="C"): return _nd.convert(self, _nd.code(self), _nd.isz(self))
    def tobytes(self, order="C"): return _nd.bytes(self if order != "F" else self.T)

    def tofile(self, f, sep="", format="%s"):
        data = self.tobytes() if not sep else sep.join(str(x) for x in self.ravel().tolist()).encode()
        if hasattr(f, "write"):
            f.write(data)
        else:
            with open(f, "wb") as h:
                h.write(data)

    def fill(self, v): _nd.fill(self, v)

    def setflags(self, write=None, align=None, uic=None):
        if write is not None:
            b = self.base
            if write and b is not None and not b.flags.writeable:
                raise ValueError("cannot set WRITEABLE flag to True of this array")
            _nd.writable(self, bool(write))

    def reshape(self, *shape, order="C", copy=None):
        s = shape[0] if len(shape) == 1 else shape
        s = tuple(s) if hasattr(s, "__iter__") else (s,)
        if order == "F":
            return self.T.reshape(s[::-1]).T
        return _nd.reshape(self, s)

    def ravel(self, order="C"): return _nd.reshape(self if order != "F" else self.T, (-1,))
    def flatten(self, order="C"): return (self if order != "F" else self.T).copy().reshape(-1)

    def resize(self, *shape, refcheck=True):
        s = shape[0] if len(shape) == 1 else shape
        raise NotImplementedError("ndarray.resize is not supported by Viper: use np.resize")

    def transpose(self, *axes):
        if len(axes) == 1 and (axes[0] is None or isinstance(axes[0], (tuple, list))):
            axes = axes[0]
        return _nd.transpose(self, axes if axes else tuple(range(self.ndim))[::-1])

    def swapaxes(self, a, b):
        o = list(range(self.ndim))
        a, b = _axis(a, self.ndim), _axis(b, self.ndim)
        o[a], o[b] = o[b], o[a]
        return _nd.transpose(self, o)

    def squeeze(self, axis=None):
        if axis is None:
            return self.reshape(tuple(x for x in self.shape if x != 1))
        ax = [_axis(a, self.ndim) for a in (axis if isinstance(axis, tuple) else (axis,))]
        if builtins.any(self.shape[a] != 1 for a in ax):
            raise ValueError("cannot select an axis to squeeze out which has size not equal to one")
        return self.reshape(tuple(x for i, x in enumerate(self.shape) if i not in ax))

    def sum(self, axis=None, dtype=None, out=None, keepdims=False, initial=None, where=None): return _run(_ADD, "add", self, axis, dtype, out, keepdims, initial, where)
    def prod(self, axis=None, dtype=None, out=None, keepdims=False, initial=None, where=None): return _run(_MUL, "multiply", self, axis, dtype, out, keepdims, initial, where)
    def max(self, axis=None, out=None, keepdims=False, initial=None, where=None): return _run(_MAX, "maximum", self, axis, None, out, keepdims, initial, where)
    def min(self, axis=None, out=None, keepdims=False, initial=None, where=None): return _run(_MIN, "minimum", self, axis, None, out, keepdims, initial, where)
    def all(self, axis=None, out=None, keepdims=False, where=None): return _run(_LAND, "logical_and", self, axis, None, out, keepdims, None, where)
    def any(self, axis=None, out=None, keepdims=False, where=None): return _run(_LOR, "logical_or", self, axis, None, out, keepdims, None, where)

    def _count(self, axis, where=None):
        if where is not None and where is not True and where is not _NoValue:
            return broadcast_to(where, self.shape).sum(axis)
        if axis is None:
            return self.size
        n = 1
        for a in (axis if isinstance(axis, tuple) else (axis,)):
            n *= self.shape[_axis(a, self.ndim)]
        return n

    def mean(self, axis=None, dtype=None, out=None, keepdims=False, where=None):
        n = self._count(axis, where)
        if isinstance(n, int) and n == 0:
            warnings.warn("Mean of empty slice.", RuntimeWarning, stacklevel=2)
        k = self.dtype.kind
        t = dtype if dtype is not None else float64 if k in "biu" else float32 if self.dtype.num_ == _F2 else None
        r = _run(_ADD, "add", self, axis, t, None, keepdims, None, where)
        r = r / n if not isinstance(n, ndarray) or not keepdims or keepdims is _NoValue else r / broadcast_to(where, self.shape).sum(axis, keepdims=True)
        if self.dtype.num_ == _F2 and dtype is None:
            r = r.astype(float16)
        return _out(r, out) if out is not None else r

    def var(self, axis=None, dtype=None, out=None, ddof=0, keepdims=False, *, where=None, mean=None, correction=None):
        if correction is not None:
            ddof = correction
        n = self._count(axis, where)
        x = self if self.dtype.kind == "f" and self.dtype.num_ != _F2 else self.astype(float32 if self.dtype.num_ == _F2 else float64) if self.dtype.kind != "O" else self
        if dtype is not None:
            x = x.astype(dtype)
        if (n <= ddof) if not isinstance(n, ndarray) else (n <= ddof).any():
            warnings.warn("Degrees of freedom <= 0 for slice", RuntimeWarning, stacklevel=2)
        if mean is None:
            m = _nd.reduce(_ADD, x, axis, None, True, None, None if where is None or where is True else where)
            m = m / (n if not isinstance(n, ndarray) else m * 0 + broadcast_to(where, self.shape).sum(axis, keepdims=True))
        else:
            m = mean
        d = x - m
        r = _run(_ADD, "add", d * d, axis, None, None, keepdims, None, where)
        q = n - ddof
        with errstate(divide="ignore", invalid="ignore"):
            r = r / (maximum(q, 0) if isinstance(q, ndarray) else float64(builtins.max(q, 0)) if self.dtype.kind != "f" else builtins.max(q, 0) or r * 0)
        if self.dtype.num_ == _F2 and dtype is None:
            r = r.astype(float16)
        return _out(r, out) if out is not None else r

    def std(self, axis=None, dtype=None, out=None, ddof=0, keepdims=False, *, where=None, mean=None, correction=None):
        return _out(sqrt(self.var(axis, dtype, None, ddof, keepdims, where=where, mean=mean, correction=correction)), out)

    def _arg(self, axis, big, keepdims):
        x = self.ravel() if axis is None else self
        r = _nd.argminmax(x, 0 if axis is None else axis, big)
        if keepdims:
            return r.reshape((1,) * self.ndim) if axis is None else r
        return _nd.unbox(r.squeeze(0 if axis is None else axis) if r.ndim else r)

    def argmax(self, axis=None, out=None, *, keepdims=False): return _out(asarray(self._arg(axis, True, keepdims)), out)
    def argmin(self, axis=None, out=None, *, keepdims=False): return _out(asarray(self._arg(axis, False, keepdims)), out)

    def cumsum(self, axis=None, dtype=None, out=None):
        return _out(_nd.accumulate(_ADD, self.ravel() if axis is None else self, axis or 0, None if dtype is None else _code(dtype)[0]), out)

    def cumprod(self, axis=None, dtype=None, out=None):
        return _out(_nd.accumulate(_MUL, self.ravel() if axis is None else self, axis or 0, None if dtype is None else _code(dtype)[0]), out)

    def sort(self, axis=-1, kind=None, order=None): self[...] = _nd.sort(self, axis, False)
    def argsort(self, axis=-1, kind=None, order=None): return _nd.sort(self.ravel() if axis is None else self, 0 if axis is None else axis, True)
    def partition(self, kth, axis=-1, kind=None, order=None): self.sort(axis)
    def argpartition(self, kth, axis=-1, kind=None, order=None): return self.argsort(axis)
    def searchsorted(self, v, side="left", sorter=None): return searchsorted(self, v, side, sorter)

    def round(self, decimals=0, out=None):
        k = self.dtype.kind
        if k in "biu" and decimals >= 0:
            return _out(self.copy() if k != "b" else self.astype(float16), out)
        if decimals == 0:
            r = rint(self)
        elif decimals > 0:
            r = rint(self * 10.0 ** decimals) / 10.0 ** decimals
        else:
            f = 10 ** -decimals
            r = (rint(self / f) * f)
            if k in "iu":
                r = r.astype(self.dtype)
        return _out(asarray(r), out)

    def clip(self, min=None, max=None, out=None): return clip(self, min, max, out)
    def dot(self, b, out=None): return dot(self, b, out)
    def nonzero(self):
        if not self.ndim:
            raise ValueError("Calling nonzero on 0d arrays is not allowed. Use np.atleast_1d(scalar).nonzero() instead. If the context of this error is of the form `arr[nonzero(cond)]`, just use `arr[cond]`.")
        return _nd.nonzero(self)
    def take(self, indices, axis=None, out=None, mode="raise"): return take(self, indices, axis, out, mode)
    def put(self, indices, values, mode="raise"): flatiter(self)[asarray(indices)] = resize(values, asarray(indices).size)
    def repeat(self, repeats, axis=None): return repeat(self, repeats, axis)
    def compress(self, condition, axis=None, out=None): return compress(condition, self, axis, out)
    def choose(self, choices, out=None, mode="raise"): return choose(self, choices, out, mode)
    def diagonal(self, offset=0, axis1=0, axis2=1): return diagonal(self, offset, axis1, axis2)
    def trace(self, offset=0, axis1=0, axis2=1, dtype=None, out=None): return self.diagonal(offset, axis1, axis2).sum(-1, dtype, out)
    def conj(self): return self
    def conjugate(self): return self
    def byteswap(self, inplace=False):
        r = _nd.swap(self)
        if inplace:
            self[...] = r
            return self
        return r
    def dump(self, file): raise NotImplementedError("pickling arrays is not supported by Viper")


globals_dtype = dtype
ndarray.__module__ = dtype.__module__ = "numpy"
_nd.setup(ndarray, _TYPES)
True_, False_ = bool_(1), bool_(0)


# ---- floating point warnings ----
_err = {"divide": "warn", "over": "warn", "under": "ignore", "invalid": "warn"}
_errcall = [None]


def _after(flags, name):
    for bit, key, text in ((1, "divide", "divide by zero"), (2, "over", "overflow"), (8, "invalid", "invalid value")):
        if flags & bit and _err[key] != "ignore":
            mode, text = _err[key], f"{text} encountered in {name}"
            if mode == "raise":
                raise FloatingPointError(text)
            if mode == "warn":
                warnings.warn(text, RuntimeWarning, stacklevel=3)
            elif mode == "call":
                _errcall[0](text, bit)
            elif mode == "print":
                print(f"Warning: {text}")


ndarray._after = staticmethod(_after)
ndarray._type_error = UFuncTypeError


class matrix(ndarray):                              # a class to derive from or to compare with, no more
    def __init__(self, *args, **kwargs): raise NotImplementedError("Viper's numpy does not have matrix")
    I = property(lambda self: None)                 # its getter() is used by those who derive from it


class memmap(ndarray):                              # joblib asks whether an object is one
    def __init__(self, *args, **kwargs): raise NotImplementedError("Viper's numpy does not have memmap")


def seterr(all=None, divide=None, over=None, under=None, invalid=None):
    old = dict(_err)
    for k, v in (("divide", divide), ("over", over), ("under", under), ("invalid", invalid)):
        v = v or all
        if v is not None:
            _err[k] = v
    return old


def geterr(): return dict(_err)


def seterrcall(f):
    old = _errcall[0]
    _errcall[0] = f
    return old


def geterrcall(): return _errcall[0]


class errstate:
    def __init__(self, *, call=_NoValue, all=None, divide=None, over=None, under=None, invalid=None): self._new = dict(all=all, divide=divide, over=over, under=under, invalid=invalid)
    def __enter__(self): self._old = seterr(**self._new)
    def __exit__(self, *a): seterr(**self._old)

    def __call__(self, f):
        import functools

        @functools.wraps(f)
        def g(*a, **k):
            with errstate(**self._new):
                return f(*a, **k)
        return g


# ---- universal functions ----
def _mask(where): return None if where is True or where is None or where is _NoValue else where


class ufunc:
    nout = 1

    def __init__(self, name, nin, op, identity=None, quiet=False):
        self.__name__, self.nin, self.nargs, self._op, self.identity, self._quiet = name, nin, nin + 1, op, identity, quiet

    def __repr__(self): return f"<ufunc '{self.__name__}'>"

    def __call__(self, *args, out=None, where=True, dtype=None, casting="same_kind", order="K", subok=True, signature=None):
        n = self.nin
        if signature is not None or casting not in ("same_kind", "unsafe"):
            raise NotImplementedError("ufunc signatures and casting rules are not supported by Viper")
        if not n <= len(args) <= n + 1:
            raise TypeError(f"{self.__name__}() takes from {n} to {n + 1} positional arguments but {len(args)} were given")
        if len(args) > n:
            out = args[n]
        if isinstance(out, tuple):
            out = out[0]
        t = None if dtype is None else _code(dtype)[0]
        _nd.clear_flags()
        if n == 1:
            r = _nd.unary(self._op, args[0], out, _mask(where), t)
        else:
            r = _nd.binary(self._op, args[0], args[1], out, _mask(where), t)
        f = _nd.flags()
        if f and not self._quiet and _nd.code(r) != _OB:
            _after(f, self.__name__)
        return r if out is not None else _nd.unbox(r)

    def _two(self):
        if self.nin != 2:
            raise ValueError("reduce only supported for binary functions")

    def reduce(self, a, axis=0, dtype=None, out=None, keepdims=False, initial=None, where=True):
        self._two()
        if self._op not in (_ADD, _MUL, _MAX, _MIN, _LAND, _LOR, _FMAX, _FMIN, _AND, _OR, _XOR):
            a = asarray(a)
            if axis is None:
                a, axis = a.ravel(), 0
            a = moveaxis(a, axis, 0)
            r = a[0] if initial is None else self(initial, a[0])
            for i in range(1, len(a)):
                r = self(r, a[i])
            return r
        return _run(self._op, self.__name__, a, axis, dtype, out, keepdims, initial, where)

    def accumulate(self, a, axis=0, dtype=None, out=None):
        self._two()
        a = asarray(a)
        return _out(_nd.accumulate(self._op, a, _axis(axis, a.ndim), None if dtype is None else _code(dtype)[0]), out)

    def outer(self, a, b, **k):
        a, b = asarray(a), asarray(b)
        return self(a.reshape(a.shape + (1,) * b.ndim), b, **k)

    def reduceat(self, a, indices, axis=0, dtype=None, out=None):
        a = moveaxis(asarray(a), axis, 0)
        idx = list(asarray(indices).tolist())
        parts = [self.reduce(a[i:j], 0, dtype) if j > i else a[i] for i, j in zip(idx, idx[1:] + [len(a)])]
        return moveaxis(stack([asarray(p) for p in parts]), 0, axis)

    def at(self, a, indices, b=None):
        idx = indices if isinstance(indices, tuple) else (indices,)
        idx = [asarray(i) for i in idx]
        full = broadcast_arrays(*idx)
        vals = None if b is None else broadcast_to(b, full[0].shape + a.shape[len(idx):])
        for k in ndindex(*full[0].shape):
            at = tuple(int(i[k]) for i in full)
            a[at] = self(a[at]) if b is None else self(a[at], vals[k])


(_ADD, _SUB, _MUL, _DIV, _FDIV, _MOD, _POW, _FMOD, _MAX, _MIN, _FMAX, _FMIN, _AND, _OR, _XOR, _LSH, _RSH, _EQ, _NE, _LT, _LE, _GT, _GE, _LAND, _LOR, _LXOR,
 _ATAN2, _HYPOT, _COPYSIGN, _LOGADD, _LOGADD2, _NEXT, _HEAVI, _GCD, _LCM, _FPOW) = range(36)
add, subtract, multiply = ufunc("add", 2, _ADD, 0), ufunc("subtract", 2, _SUB), ufunc("multiply", 2, _MUL, 1)
divide = true_divide = ufunc("divide", 2, _DIV)
floor_divide, remainder, power, fmod = ufunc("floor_divide", 2, _FDIV), ufunc("remainder", 2, _MOD), ufunc("power", 2, _POW), ufunc("fmod", 2, _FMOD)
mod, pow = remainder, power
maximum, minimum = ufunc("maximum", 2, _MAX, None, True), ufunc("minimum", 2, _MIN, None, True)
fmax, fmin = ufunc("fmax", 2, _FMAX, None, True), ufunc("fmin", 2, _FMIN, None, True)
bitwise_and, bitwise_or, bitwise_xor = ufunc("bitwise_and", 2, _AND, -1), ufunc("bitwise_or", 2, _OR, 0), ufunc("bitwise_xor", 2, _XOR, 0)
left_shift, right_shift = ufunc("left_shift", 2, _LSH), ufunc("right_shift", 2, _RSH)
bitwise_left_shift, bitwise_right_shift = left_shift, right_shift
equal, not_equal, less = ufunc("equal", 2, _EQ, None, True), ufunc("not_equal", 2, _NE, None, True), ufunc("less", 2, _LT, None, True)
less_equal, greater, greater_equal = ufunc("less_equal", 2, _LE, None, True), ufunc("greater", 2, _GT, None, True), ufunc("greater_equal", 2, _GE, None, True)
logical_and, logical_or, logical_xor = ufunc("logical_and", 2, _LAND, True, True), ufunc("logical_or", 2, _LOR, False, True), ufunc("logical_xor", 2, _LXOR, False, True)
arctan2, hypot, copysign = ufunc("arctan2", 2, _ATAN2), ufunc("hypot", 2, _HYPOT, 0), ufunc("copysign", 2, _COPYSIGN)
logaddexp, logaddexp2 = ufunc("logaddexp", 2, _LOGADD, -inf), ufunc("logaddexp2", 2, _LOGADD2, -inf)
nextafter, heaviside, gcd, lcm, float_power = ufunc("nextafter", 2, _NEXT), ufunc("heaviside", 2, _HEAVI, None, True), ufunc("gcd", 2, _GCD, 0), ufunc("lcm", 2, _LCM), ufunc("float_power", 2, _FPOW)
atan2 = arctan2
(negative, positive, absolute, sign, invert, sqrt, square, cbrt, exp, exp2, expm1, log, log2, log10, log1p, sin, cos, tan, arcsin, arccos, arctan, sinh, cosh, tanh,
 arcsinh, arccosh, arctanh, floor, ceil, trunc, rint, reciprocal, deg2rad, rad2deg, fabs, spacing, isnan, isinf, isfinite, signbit, logical_not) = \
    [ufunc(n, 1, i, None, n in ("sign", "isnan", "isinf", "isfinite", "signbit", "logical_not")) for i, n in enumerate(
        ["negative", "positive", "absolute", "sign", "invert", "sqrt", "square", "cbrt", "exp", "exp2", "expm1", "log", "log2", "log10", "log1p", "sin", "cos", "tan", "arcsin", "arccos",
         "arctan", "sinh", "cosh", "tanh", "arcsinh", "arccosh", "arctanh", "floor", "ceil", "trunc", "rint", "reciprocal", "deg2rad", "rad2deg", "fabs", "spacing", "isnan", "isinf",
         "isfinite", "signbit", "logical_not"])]
bitwise_not = bitwise_invert = invert
radians, degrees, conjugate = ufunc("radians", 1, 32), ufunc("degrees", 1, 33), ufunc("conjugate", 1, 1)
conj, asin, acos, atan, asinh, acosh, atanh = conjugate, arcsin, arccos, arctan, arcsinh, arccosh, arctanh


def matmul(a, b, /, out=None): return _out(_nd.matmul(a, b), out)
def divmod(a, b): return floor_divide(a, b), remainder(a, b)


def modf(x):
    x = asarray(x)
    i = trunc(x)
    with errstate(invalid="ignore"):
        return copysign(where(isinf(x), 0.0, x - i), x)[()], i


def frexp(x):
    x = asarray(x, float64)
    m, ex = zip(*[math.frexp(v) for v in x.ravel().tolist()]) if x.size else ((), ())
    return array(m, float64).reshape(x.shape)[()], array(ex, int32).reshape(x.shape)[()]


def ldexp(x, i): return asarray(x) * exp2(asarray(i).astype(float64))


# ---- creation ----
def _shared(buffer):
    """The memory of an object as an array, or None if it has none."""
    try:
        m = memoryview(buffer)
    except (TypeError, BufferError):
        return None
    c = "?bhiqBHIQefd".find(m.format)           # in the order of the types
    if m.format in "lL":
        c = (3 if m.itemsize == 4 else 4) + (4 if m.format == "L" else 0)
    if c < 0:
        return None
    if m.ndim == 1 and not m.contiguous:
        return None
    return _nd.foreign(m, c, m.itemsize, 0, m.shape, None, m, True)


def _interface(object, i):
    """The array described by an __array_interface__."""
    if not isinstance(i, dict):
        raise ValueError("Invalid __array_interface__ value, must be a dict")
    if "typestr" not in i:
        raise ValueError("Missing __array_interface__ typestr")
    c, z = _code(i["typestr"])
    if "shape" not in i:
        raise ValueError("Missing __array_interface__ shape")
    where, shape, strides = i.get("data"), i["shape"], i.get("strides")
    if isinstance(where, tuple):
        return _nd.foreign(where[0], c, z or _SIZES[c], 0, shape, strides, object, not where[1])
    owner = object if where is None else where
    return _nd.foreign(memoryview(owner), c, z or _SIZES[c], i.get("offset", 0), shape, strides, owner, True)


def array(object, dtype=None, *, copy=True, order="K", subok=False, ndmin=0, like=None):
    c, z = _code(dtype)
    if isinstance(object, ndarray):
        if not copy and (dtype is None or object.dtype == globals_dtype(dtype)):
            r = object
        else:
            r = object.astype(dtype) if dtype is not None else object.copy()
    else:
        if not isinstance(object, (type, generic, bytes, str, int, float, list, tuple)):
            r = _shared(object) if hasattr(object, "__buffer__") else None
            if r is None and (i := getattr(object, "__array_interface__", None)) is not None:
                r = _interface(object, i)
            if r is None and (f := getattr(object, "__array__", None)) is not None:
                r = f()
                copy = False
            if r is not None:
                return array(r, dtype, copy=copy, ndmin=ndmin)
        if isinstance(object, (range, memoryview, bytearray)):
            object = list(object)
        r = _nd.array(object, c, z)
    if r.ndim < ndmin:
        r = r.reshape((1,) * (ndmin - r.ndim) + r.shape)
    return r


def asarray(a, dtype=None, order=None, *, copy=None, device=None, like=None):
    if type(a) is ndarray and dtype is None:
        return a.copy() if copy else a
    return array(a, dtype, copy=bool(copy))


asanyarray = asfortranarray = ascontiguousarray = asarray


def asarray_chkfinite(a, dtype=None, order=None):
    a = asarray(a, dtype)
    if a.dtype.kind == "f" and not isfinite(a).all():
        raise ValueError("array must not contain infs or NaNs")
    return a


def require(a, dtype=None, requirements=None): return asarray(a, dtype)
def _shape(s): return tuple(s) if hasattr(s, "__iter__") else (s,)


def zeros(shape, dtype=float, order="C", device=None, like=None):
    c, z = _code(dtype or float)
    r = _nd.make(_shape(shape), c, z)
    if c == _OB:
        r.fill(0)
    return r


def empty(shape, dtype=float, order="C", device=None, like=None): return _nd.make(_shape(shape), *_code(dtype or float))
def full(shape, fill_value, dtype=None, order="C", device=None, like=None):
    d = asarray(fill_value).dtype if dtype is None else globals_dtype(dtype)
    return _nd.fill(empty(shape, d), fill_value)
def ones(shape, dtype=None, order="C", device=None, like=None): return _nd.fill(empty(shape, dtype), 1)
def zeros_like(a, dtype=None, order="K", subok=True, shape=None, device=None, like=None):
    a = asarray(a)
    return zeros(a.shape if shape is None else shape, dtype or a.dtype)
def ones_like(a, dtype=None, order="K", subok=True, shape=None, device=None, like=None):
    a = asarray(a)
    return ones(a.shape if shape is None else shape, dtype or a.dtype)
def empty_like(a, dtype=None, order="K", subok=True, shape=None, device=None, like=None): return zeros_like(a, dtype, shape=shape)
def full_like(a, fill_value, dtype=None, order="K", subok=True, shape=None, device=None, like=None):
    a = asarray(a)
    return full(a.shape if shape is None else shape, fill_value, dtype or a.dtype)


def eye(N, M=None, k=0, dtype=float, order="C", device=None, like=None):
    M = N if M is None else M
    r = zeros((N, M), dtype)
    i = arange(builtins.max(0, -k), builtins.min(N, M - k))
    if i.size:
        r[i, i + k] = 1
    return r


def identity(n, dtype=None, device=None, like=None): return eye(n, dtype=dtype)


def arange(start=None, stop=None, step=None, dtype=None, device=None, like=None):
    if stop is None:
        start, stop = 0, start
    step = 1 if step is None else step
    a, b, s = (x.item() if isinstance(x, (generic, ndarray)) else x for x in (start, stop, step))
    if s == 0:
        raise ZeroDivisionError("division by zero") if not isinstance(s, float) else ValueError("Maximum allowed size exceeded")
    n = builtins.max(0, math.ceil((b - a) / s))
    c = _code(dtype)[0] if dtype is not None else result_type(*[x for x in (start, stop, step) if x is not None]).num_
    if dtype is not None and c < _F2:
        a, s = int(a), int(a + s) - int(a)
    return _nd.arange(a, s, n, c)


def linspace(start, stop, num=50, endpoint=True, retstep=False, dtype=None, axis=0, device=None):
    num = num.__index__()
    if num < 0:
        raise ValueError(f"Number of samples, {num}, must be non-negative.")
    div = num - 1 if endpoint else num
    start, stop = asarray(start) * 1.0, asarray(stop) * 1.0
    delta = asarray(subtract(stop, start))
    y = arange(num, dtype=float64).reshape((-1,) + (1,) * delta.ndim)
    if div > 0:
        step = delta / div
        y = y * step if not any(step == 0) else y / div * delta
    else:
        step = nan
        y = y * delta
    y = y + start
    if endpoint and num > 1:
        y[-1, ...] = stop
    if axis != 0:
        y = moveaxis(y, 0, axis)
    if dtype is not None:
        if globals_dtype(dtype).kind in "iu":
            y = floor(y)
        y = y.astype(dtype)
    return (y, step) if retstep else y


def logspace(start, stop, num=50, endpoint=True, base=10.0, dtype=None, axis=0):
    y = power(base, linspace(start, stop, num, endpoint, axis=axis))
    return y if dtype is None else y.astype(dtype)


def geomspace(start, stop, num=50, endpoint=True, dtype=None, axis=0):
    a, b = asarray(start, float64), asarray(stop, float64)
    if any(a == 0) or any(b == 0):
        raise ValueError("Geometric sequence cannot include zero")
    s = sign(a)
    a, b = a / s, b / s
    r = logspace(log10(a), log10(b), num, endpoint, 10.0)
    if num > 0:
        r[0] = a
        if num > 1 and endpoint:
            r[-1] = b
    r = r * s
    return moveaxis(r, 0, axis).astype(dtype or float64)


def fromiter(it, dtype, count=-1, device=None, like=None):
    v = []
    for x in it:
        if len(v) == count:
            break
        v.append(x)
    return array(v, dtype)


def fromfunction(f, shape, *, dtype=float, **k): return f(*indices(shape, dtype), **k)


def frombuffer(buffer, dtype=float, count=-1, offset=0, device=None, like=None):
    c, z = _code(dtype)
    z = z or _SIZES[c]
    if z <= 0:
        raise ValueError("itemsize cannot be zero in type")
    try:
        m = memoryview(buffer)
    except TypeError:
        raise TypeError(f"a bytes-like object is required, not {type(buffer).__name__!r}") from None
    size = m.nbytes
    if offset < 0 or offset > size:
        raise ValueError(f"offset must be non-negative and no greater than buffer length ({size})")
    if count < 0:
        if (size - offset) % z:
            raise ValueError("buffer size must be a multiple of element size")
        count = (size - offset) // z
    elif size - offset < count * z:
        raise ValueError("buffer is smaller than requested size")
    return _nd.foreign(m, c, z, offset, (count,), None, buffer if isinstance(buffer, (bytes, ndarray)) else m, True)


def fromstring(string, dtype=float, count=-1, *, sep):
    if not sep:
        raise ValueError("The binary mode of fromstring is removed, use frombuffer instead")
    parts = string.split(sep) if sep.strip() else string.split()
    return array([float(x) for x in parts if x.strip()][:None if count < 0 else count], float64).astype(dtype)


def fromfile(file, dtype=float, count=-1, sep="", offset=0):
    with open(file, "rb") as f:
        data = f.read()
    if sep:
        return fromstring(data.decode(), dtype, count, sep=sep)
    z = globals_dtype(dtype).itemsize
    return frombuffer(bytearray(data[:len(data) // z * z + offset]), dtype, count, offset)


def copy(a, order="K", subok=False): return array(a)


def copyto(dst, src, casting="same_kind", where=True):
    if where is True:
        dst[...] = src
    else:
        m = broadcast_to(where, dst.shape)
        dst[m] = broadcast_to(src, dst.shape)[m]


def meshgrid(*xi, copy=True, sparse=False, indexing="xy"):
    if indexing not in ("xy", "ij"):
        raise ValueError("Valid values for `indexing` are 'xy' and 'ij'.")
    n = len(xi)
    out = [asarray(x).reshape((1,) * i + (-1,) + (1,) * (n - 1 - i)) for i, x in enumerate(xi)]
    if indexing == "xy" and n > 1:
        out[0] = out[0].reshape((1, -1) + (1,) * (n - 2))
        out[1] = out[1].reshape((-1, 1) + (1,) * (n - 2))
    if not sparse:
        out = broadcast_arrays(*out)
    return tuple(x.copy() for x in out) if copy else tuple(out)


def indices(dimensions, dtype=int, sparse=False):
    n = len(dimensions)
    parts = [arange(d, dtype=dtype).reshape((1,) * i + (d,) + (1,) * (n - 1 - i)) for i, d in enumerate(dimensions)]
    return tuple(parts) if sparse else stack([broadcast_to(p, dimensions) for p in parts]) if n else empty((0,), dtype)


class _Grid:
    def __init__(self, sparse): self._sparse = sparse

    def __getitem__(self, key):
        def line(s):
            a, st = s.start or 0, 1 if s.step is None else s.step
            if isinstance(st, complex):
                raise NotImplementedError("complex steps are not supported by Viper")
            return arange(a, s.stop, st)
        if isinstance(key, slice):
            return line(key)
        g = meshgrid(*[line(s) for s in key], indexing="ij", sparse=self._sparse)
        return g if self._sparse else stack(g)


mgrid, ogrid = _Grid(False), _Grid(True)


class _Concat:
    def __init__(self, axis): self._ax = axis

    def __getitem__(self, key):
        parts = []
        for k in key if isinstance(key, tuple) else (key,):
            if isinstance(k, slice):
                k = arange(k.start or 0, k.stop, k.step)
            k = atleast_1d(k)
            parts.append(k if not self._ax else k.reshape(-1, 1) if k.ndim == 1 else k)
        return concatenate(parts, axis=-1 if self._ax or parts[0].ndim > 1 else 0)


r_, c_ = _Concat(0), _Concat(1)


class _S:
    def __getitem__(self, k): return k


s_ = index_exp = _S()


def ix_(*args):
    out = []
    for i, x in enumerate(args):
        x = asarray(x)
        if x.ndim != 1:
            raise ValueError("Cross index must be 1 dimensional")
        if x.dtype.kind == "b":
            x = flatnonzero(x)
        out.append((x if x.size else x.astype(int64)).reshape((1,) * i + (-1,) + (1,) * (len(args) - 1 - i)))
    return tuple(out)


def tri(N, M=None, k=0, dtype=float, device=None, like=None): return greater_equal.outer(arange(N), arange(-k, (N if M is None else M) - k)).astype(dtype)
def tril(m, k=0):
    m = asarray(m)
    return where(tri(*m.shape[-2:], k=k, dtype=bool), m, zeros(1, m.dtype))
def triu(m, k=0):
    m = asarray(m)
    return where(tri(*m.shape[-2:], k=k - 1, dtype=bool), zeros(1, m.dtype), m)
def tril_indices(n, k=0, m=None): return nonzero(tri(n, m, k, bool))
def triu_indices(n, k=0, m=None): return nonzero(~tri(n, m, k - 1, bool))
def diag_indices(n, ndim=2): return (arange(n),) * ndim
def vander(x, N=None, increasing=False):
    x = asarray(x)
    N = len(x) if N is None else N
    p = arange(N) if increasing else arange(N)[::-1]
    return x.reshape(-1, 1) ** p


# ---- types of results ----
def result_type(*args):
    c, weak = -1, []
    for a in args:
        if type(a) in (int, float, bool):
            weak.append(a)
            continue
        d = a.dtype if isinstance(a, (ndarray, generic)) else dtype(a)
        c = d.num_ if c < 0 else _nd.promote(c, d.num_)
        size = d.itemsize
    for a in weak:
        if c < 0 or (len(weak) and c == _B1):
            c = _nd.dtype_of(a) if c < 0 else _nd.promote(c, _nd.dtype_of(a))
        elif isinstance(a, float) and c < _F2:
            c = _F8
    for a in weak:
        if isinstance(a, float) and c < _F2:
            c = _F8
        elif type(a) is int and c == _B1:
            c = _I8
    if c >= _US:
        return _dt(c, builtins.max(d.itemsize if d.num_ == c else 0 for d in [x.dtype if isinstance(x, (ndarray, generic)) else dtype(x) for x in args]))
    return _dt(c)


def promote_types(a, b): return result_type(dtype(a), dtype(b))
def common_type(*a): return result_type(float64 if builtins.any(asarray(x).dtype.kind != "f" for x in a) else asarray(a[0]).dtype, *[asarray(x).dtype for x in a]).type
def min_scalar_type(a):
    x = asarray(a)
    if x.ndim or x.dtype.kind not in "iu":
        return x.dtype
    v = x.item()
    for t in (uint8, uint16, uint32, uint64) if v >= 0 else (int8, int16, int32, int64):
        if iinfo(t).min <= v <= iinfo(t).max:
            return dtype(t)
    return x.dtype


def can_cast(a, b, casting="safe"):
    if type(a) in (int, float):
        raise TypeError("can_cast() does not support Python ints, floats, and complex because the result used to depend on the value.\nThis change was part of adopting NEP 50, we may explicitly allow them again in the future.")
    a = a.dtype if isinstance(a, (ndarray, generic)) else dtype(a)
    b = dtype(b)
    if casting == "unsafe" or a == b:
        return True
    if casting in ("no", "equiv"):
        return False
    if a.num_ == b.num_:
        return a.itemsize <= b.itemsize
    if casting == "same_kind":
        order = "buifSUO"
        if order.index(a.kind) <= order.index(b.kind) and not (a.kind == "i" and b.kind == "u"):
            return True
        return a.kind == b.kind or (a.kind == "u" and b.kind == "i")
    return _nd.promote(a.num_, b.num_) == b.num_


def issubdtype(a, b):
    def cls(t): return t if isinstance(t, type) and issubclass(t, generic) else dtype(t).type
    return issubclass(cls(a), cls(b))


def isdtype(d, kind):
    kinds = {"bool": "b", "signed integer": "i", "unsigned integer": "u", "integral": "iu", "real floating": "f", "complex floating": "c", "numeric": "iuf"}
    return builtins.any(dtype(d).kind in kinds[k] if isinstance(k, str) else dtype(d) == k for k in (kind if isinstance(kind, tuple) else (kind,)))


class iinfo:
    def __init__(self, t):
        self.dtype = d = t.dtype if isinstance(t, (ndarray, generic)) else dtype(t)
        if d.kind not in "iu":
            raise ValueError(f"Invalid integer data type {d.kind!r}.")
        self.bits, self.kind, self.key = d.itemsize * 8, d.kind, d.kind + str(d.itemsize * 8)
        self.min, self.max = (0, 2 ** self.bits - 1) if d.kind == "u" else (-2 ** (self.bits - 1), 2 ** (self.bits - 1) - 1)

    def __str__(self):
        line = "-" * 63
        return f"Machine parameters for {self.dtype}\n{line}\nmin = {self.min}\nmax = {self.max}\n{line}\n"

    def __repr__(self): return f"iinfo(min={self.min}, max={self.max}, dtype={self.dtype})"


class finfo:
    def __init__(self, t):
        d = t.dtype if isinstance(t, (ndarray, generic)) else dtype(t)
        if d.kind != "f":
            raise ValueError(f"data type {d.type!r} not inexact")
        self.dtype, self.bits, k = d, d.itemsize * 8, d.type
        self.nmant, self.maxexp, self.precision = {16: (10, 16, 3), 32: (23, 128, 6), 64: (52, 1024, 15)}[self.bits]
        self.eps, self.epsneg = k(2.0 ** -self.nmant), k(2.0 ** (-self.nmant - 1))
        self.minexp = 2 - self.maxexp
        self.tiny = self.smallest_normal = k(2.0 ** self.minexp)
        self.smallest_subnormal = k(2.0 ** (self.minexp - self.nmant))
        self.max = k((2.0 - 2.0 ** -self.nmant) * 2.0 ** (self.maxexp - 1))
        self.min, self.resolution = -self.max, k(10.0 ** -self.precision)
        self.iexp = self.nexp = {16: 5, 32: 8, 64: 11}[self.bits]
        self.machep, self.negep = -self.nmant, -self.nmant - 1

    def __str__(self):
        line, t = "-" * 63, {16: 4, 32: 7, 64: 16}[self.bits]

        def f(x): return format_float_scientific(x, precision=t, unique=False)
        return (f"Machine parameters for {self.dtype}\n{line}\nprecision = {self.precision:3}   resolution = {f(self.resolution)}\n"
                f"machep = {self.machep:6}   eps =        {f(self.eps)}\nnegep =  {self.negep:6}   epsneg =     {f(self.epsneg)}\n"
                f"minexp = {self.minexp:6}   tiny =       {f(self.tiny)}\nmaxexp = {self.maxexp:6}   max =        {f(self.max)}\n"
                f"nexp =   {self.nexp:6}   min =        -max\nsmallest_normal = {f(self.smallest_normal)}   smallest_subnormal = {f(self.smallest_subnormal)}\n{line}\n")

    def __repr__(self): return f"finfo(resolution={self.resolution}, min={self.min}, max={self.max}, dtype={self.dtype})"


# ---- printing ----
_print = {"edgeitems": 3, "threshold": 1000, "floatmode": "maxprec", "precision": 8, "suppress": False, "linewidth": 75, "nanstr": "nan", "infstr": "inf", "sign": "-", "formatter": None,
          "legacy": False, "override_repr": None}


def _check_print(**k):
    if k.get("floatmode") not in (None, "fixed", "unique", "maxprec", "maxprec_equal"):
        raise ValueError("floatmode option must be one of 'fixed', 'unique', 'maxprec', 'maxprec_equal'")
    if k.get("sign") not in (None, "-", "+", " "):
        raise ValueError("sign option must be one of ' ', '+', or '-'")
    r = {a: b for a, b in k.items() if b is not None}
    if r.get("floatmode") == "fixed" and k.get("precision") is None and k.get("_set"):
        pass
    r.pop("_set", None)
    return r


def set_printoptions(precision=None, threshold=None, edgeitems=None, linewidth=None, suppress=None, nanstr=None, infstr=None, formatter=None, sign=None, floatmode=None, *, legacy=None, override_repr=None):
    _print.update(_check_print(precision=precision, threshold=threshold, edgeitems=edgeitems, linewidth=linewidth, suppress=suppress, nanstr=nanstr, infstr=infstr, sign=sign, floatmode=floatmode))
    _print["formatter"], _print["override_repr"] = formatter, override_repr


def get_printoptions(): return dict(_print)


class printoptions:
    def __init__(self, **k): self._k = k

    def __enter__(self):
        self._old = dict(_print)
        set_printoptions(**self._k)
        return get_printoptions()

    def __exit__(self, *a): _print.update(self._old)


def _text(x, exp, precision=None, unique=True, trim="k", sign=False, min_digits=None):
    """Decimal text of a float scalar: the shortest that identifies it, unless precision or unique=False limit it."""
    s = _nd.text(x, exp, -1 if precision is None else precision, unique)
    m, _, ex = s.partition("e")
    a, _, f = m.partition(".")
    if trim in ".-0" or unique:
        f = f.rstrip("0")
    if min_digits and unique and len(f) < min_digits:   # digits past the shortest are those of the exact value
        s = _nd.text(x, exp, min_digits, False)
        m, _, ex = s.partition("e")
        a, _, f = m.partition(".")
    if trim == "0" and not f:
        f = "0"
    if sign and not a.startswith("-"):
        a = "+" + a
    m = a if trim == "-" and not f else a + "." + f
    return m + ("e" + ex if exp else "")


def _scalar_text(x):
    v = float(asarray(x).tolist())
    if v != v or v in (inf, -inf):
        return repr(v)
    c = _nd.dtype_of(x)
    if c == _F8:
        return repr(v)
    a = builtins.abs(v)
    top = 1e3 if c == _F2 else 1e6
    exp = a != 0 and (a >= 1e16 or a < 1e-4) if c == _F8 else a != 0 and (a < 1e-4 or a >= top)
    s = _nd.text(x, exp, -1, True)
    if exp:
        m, _, ex = s.partition("e")
        return m + "e" + ex
    return s if "." in s else s + ".0"


def format_float_positional(x, precision=None, unique=True, fractional=True, trim="k", sign=False, pad_left=None, pad_right=None, min_digits=None):
    s = _text(x if isinstance(x, floating) else float64(x), False, precision, unique, trim, sign, min_digits)
    a, dot_, f = s.partition(".")
    if pad_left is not None:
        a = a.rjust(pad_left)
    if pad_right is not None:
        f = f.ljust(pad_right) if dot_ else " " * (pad_right + 1)
    return a + dot_ + f


def format_float_scientific(x, precision=None, unique=True, trim="k", sign=False, pad_left=None, exp_digits=None, min_digits=None):
    s = _text(x if isinstance(x, floating) else float64(x), True, precision, unique, trim, sign, min_digits)
    m, _, ex = s.partition("e")
    if exp_digits is not None and exp_digits > 0:
        ex = ex[0] + ex[1:].lstrip("0").rjust(exp_digits, "0")
    if pad_left is not None:
        m = " " * (pad_left - len(m.partition(".")[0])) + m
    return m + "e" + ex


def _float_formatter(data, o):
    fin = data[isfinite(data)]
    mode, sgn, prec = o["floatmode"], o["sign"], None if o["floatmode"] == "unique" else o["precision"]
    nz = absolute(fin[fin != 0])
    exp, left, right, esize, uniq, mind, trim = False, 0, 0, -1, True, None, "."
    if len(nz):
        hi, lo = nz.max(), nz.min()
        with errstate(over="ignore"):
            exp = bool(hi >= 10.0 ** builtins.min(8, finfo(data.dtype).precision) or (not o["suppress"] and (lo < 0.0001 or hi / lo > 1000.0)))
    fixed = mode == "fixed"
    if len(fin):
        uniq = not fixed
        t = "k" if fixed else "."
        strs = [_text(x, exp, prec, uniq, t, sgn == "+") for x in fin]
        if exp:
            parts = [s.partition("e") for s in strs]
            ip, fp = zip(*[p[0].split(".") for p in parts])
            esize = builtins.max(len(p[2].lstrip("+-").lstrip("0").rjust(2, "0")) for p in parts)
            trim, prec = "k", builtins.max(len(s) for s in fp)
            mind, left = prec, builtins.max(len(s) for s in ip)
            right = esize + 2 + prec
        else:
            ip, fp = zip(*[s.split(".") for s in strs])
            left, right = builtins.max(len(s) for s in ip), builtins.max(len(s) for s in fp)
            if mode in ("fixed", "maxprec_equal"):
                prec = mind = right
                trim = "k"
            else:
                trim, mind = ".", 0
    if sgn == " " and not signbit(fin).any():
        left += 1
    if data.size != fin.size:
        neg = sgn != "-" or bool((data[isinf(data)] < 0).any())
        left = builtins.max(left, len(o["nanstr"]) - right - 1, len(o["infstr"]) + neg - right - 1)

    def f(x):
        if not math.isfinite(x):
            s = ("+" if sgn == "+" else "") + o["nanstr"] if x != x else ("-" if x < 0 else "+" if sgn == "+" else "") + o["infstr"]
            return s.rjust(left + right + 1)
        if exp:
            return format_float_scientific(x, prec, uniq, trim, sgn == "+", left, esize, mind)
        return format_float_positional(x, prec, uniq, True, trim, sgn == "+", left, right, mind)
    return f


def _formatter(data, o):
    k, custom = data.dtype.kind, o["formatter"]
    if custom:
        custom = {a: b for a, b in custom.items() if b is not None}
        for key in {"b": ["bool"], "i": ["int", "int_kind"], "u": ["int", "int_kind"], "f": ["float", "float_kind"], "O": ["object"], "U": ["numpystr", "str_kind"], "S": ["numpystr", "str_kind"]}[k] + ["all"]:
            if key in custom:
                return custom[key]
    if k == "b":
        return lambda x: (" True" if data.ndim else "True") if x else "False"
    if k in "iu":
        w = 0
        if data.size:
            sgn, top, low = o["sign"], data.max().item(), data.min().item()
            if sgn == " " and low < 0:
                sgn = "-"
            w = builtins.max(len(str(top)) + (top >= 0 and sgn in "+ "), len(str(low)))
            return lambda x: format(x.item(), f"{sgn}{w}d")
        return str
    if k == "f":
        return _float_formatter(data, o)
    if k == "O":
        return lambda x: f"list({x!r})" if type(x) is list else repr(x)
    return lambda x: repr(x.item())


def _edges(a, n):
    for i in range(a.ndim):
        if a.shape[i] > 2 * n:
            a = concatenate((take(a, arange(n), i), take(a, arange(-n, 0), i)), axis=i)
    return a


def _render(a, f, width, prefix, sep, edge, dots):
    def line(s, cur, word, w, hang):
        if len(cur) + len(word) > w and len(cur) > len(hang):
            return s + cur.rstrip() + "\n", hang + word
        return s, cur + word

    def pretty(s, cur, word, w, hang):
        words = word.splitlines()
        if len(words) == 1:
            return line(s, cur, word, w, hang)
        top = builtins.max(len(x) for x in words)
        if len(cur) + top > w and len(cur) > len(hang):
            s, cur, ind = s + cur.rstrip() + "\n", hang + words[0], hang
        else:
            ind = len(cur) * " "
            cur += words[0]
        for x in words[1:]:
            s += cur.rstrip() + "\n"
            cur = ind + x
        return s, cur + (top - len(words[-1])) * " "

    def rec(index, hang, w):
        left = a.ndim - len(index)
        if left == 0:
            return f(a[index])
        nxt, nw, n = hang + " ", w - 1, a.shape[len(index)]
        cut = dots and 2 * edge < n
        lead, trail = (edge, edge) if cut else (0, n)
        s = ""
        if left == 1:
            ew = w - builtins.max(len(sep.rstrip()), 1)
            cur = hang
            for i in range(lead):
                s, cur = pretty(s, cur, rec(index + (i,), nxt, nw), ew, hang)
                cur += sep
            if cut:
                s, cur = line(s, cur, dots, ew, hang)
                cur += sep
            for i in range(trail, 1, -1):
                s, cur = pretty(s, cur, rec(index + (-i,), nxt, nw), ew, hang)
                cur += sep
            s, cur = pretty(s, cur, rec(index + (-1,), nxt, nw), w - 1, hang)
            s += cur
        else:
            gap = sep.rstrip() + "\n" * (left - 1)
            for i in range(lead):
                s += hang + rec(index + (i,), nxt, nw) + gap
            if cut:
                s += hang + dots + gap
            for i in range(trail, 1, -1):
                s += hang + rec(index + (-i,), nxt, nw) + gap
            s += hang + rec(index + (-1,), nxt, nw)
        return "[" + s[len(hang):] + "]"
    return rec((), prefix, width)


def array2string(a, max_line_width=None, precision=None, suppress_small=None, separator=" ", prefix="", *, formatter=None, threshold=None, edgeitems=None, sign=None, floatmode=None, suffix="", legacy=None, style=None):
    a = asarray(a)
    o = dict(_print)
    o.update(_check_print(precision=precision, threshold=threshold, edgeitems=edgeitems, linewidth=max_line_width, suppress=suppress_small, sign=sign, floatmode=floatmode))
    if formatter is not None:
        o["formatter"] = formatter
    if not a.size:
        return "[]"
    big = a.size > o["threshold"]
    data = _edges(a, o["edgeitems"]) if big else a
    return _render(a, _formatter(data, o), o["linewidth"] - len(suffix), " " * (len(prefix) + 1), separator, o["edgeitems"], "..." if big else "")


def _array2(a, w, p, s): return array2string(a, w, p, s, " ", "")


def array_str(a, max_line_width=None, precision=None, suppress_small=None):
    return str(a[()]) if not a.ndim else array2string(a, max_line_width, precision, suppress_small, " ", "")


def array_repr(a, max_line_width=None, precision=None, suppress_small=None):
    w = max_line_width or _print["linewidth"]
    body = array2string(a, w, precision, suppress_small, ", ", "array(", suffix=")")
    extra = []
    if not a.size and a.shape != (0,) or a.size > _print["threshold"]:
        extra.append(f"shape={a.shape}")
    if a.dtype.num_ not in (_B1, _I8, _F8) or not a.size:
        extra.append(f"dtype={repr(str(a.dtype)) if a.dtype.num_ >= _US else a.dtype.name}")
    if not extra:
        return "array(" + body + ")"
    s, x = "array(" + body + ",", ", ".join(extra) + ")"
    return s + ("\n      " if len(s) - (s.rfind("\n") + 1) + len(x) + 1 > w else " ") + x


# ---- shapes ----
def shape(a): return asarray(a).shape
def ndim(a): return asarray(a).ndim
def size(a, axis=None): return asarray(a).size if axis is None else asarray(a).shape[axis]
def reshape(a, /, shape, order="C", *, copy=None): return asarray(a).reshape(shape, order=order)
def ravel(a, order="C"): return asarray(a).ravel(order)
def transpose(a, axes=None): return asarray(a).transpose(axes)
permute_dims = transpose
def matrix_transpose(x): return asarray(x).mT
def swapaxes(a, axis1, axis2): return asarray(a).swapaxes(axis1, axis2)
def squeeze(a, axis=None): return asarray(a).squeeze(axis)


def expand_dims(a, axis):
    a = asarray(a)
    ax = axis if isinstance(axis, (tuple, list)) else (axis,)
    n = a.ndim + len(ax)
    ax = [_axis(x, n) for x in ax]
    if len(set(ax)) != len(ax):
        raise ValueError("repeated axis")
    it = iter(a.shape)
    return a.reshape([1 if i in ax else next(it) for i in range(n)])


def moveaxis(a, source, destination):
    a = asarray(a)
    src = [_axis(x, a.ndim) for x in (source if isinstance(source, (tuple, list)) else (source,))]
    dst = [_axis(x, a.ndim) for x in (destination if isinstance(destination, (tuple, list)) else (destination,))]
    if len(src) != len(dst):
        raise ValueError("`source` and `destination` arguments must have the same number of elements")
    o = [n for n in range(a.ndim) if n not in src]
    for d, s in builtins.sorted(zip(dst, src)):
        o.insert(d, s)
    return a.transpose(o)


def rollaxis(a, axis, start=0):
    a = asarray(a)
    axis = _axis(axis, a.ndim)
    start = start + a.ndim if start < 0 else start
    o = list(range(a.ndim))
    o.remove(axis)
    o.insert(start - 1 if axis < start else start, axis)
    return a.transpose(o)


def atleast_1d(*a):
    r = [asarray(x).reshape(1) if not asarray(x).ndim else asarray(x) for x in a]
    return r[0] if len(r) == 1 else tuple(r)


def atleast_2d(*a):
    r = [x.reshape(1, 1) if not x.ndim else x[newaxis, :] if x.ndim == 1 else x for x in map(asarray, a)]
    return r[0] if len(r) == 1 else tuple(r)


def atleast_3d(*a):
    r = [x.reshape(1, 1, 1) if not x.ndim else x[newaxis, :, newaxis] if x.ndim == 1 else x[:, :, newaxis] if x.ndim == 2 else x for x in map(asarray, a)]
    return r[0] if len(r) == 1 else tuple(r)


def broadcast_to(a, shape, subok=False): return _nd.stretch(asarray(a), _shape(shape))


def broadcast_shapes(*shapes):
    try:
        return _nd.broadcast([_nd.make(_shape(s), _B1, 0) if 0 in _shape(s) else broadcast_to(False, _shape(s)) for s in shapes])
    except ValueError:
        out = []
        for s in shapes:
            out.append(_shape(s))
        raise ValueError("shape mismatch: objects cannot be broadcast to a single shape.  Mismatch is between arg 0 with shape "
                         f"{out[0]} and arg 1 with shape {out[1]}.") from None


def broadcast_arrays(*args, subok=False):
    a = [asarray(x) for x in args]
    s = broadcast_shapes(*[x.shape for x in a])
    return tuple(x if x.shape == s else broadcast_to(x, s) for x in a)


def concatenate(arrays, /, axis=0, out=None, *, dtype=None, casting="same_kind"):
    a = [asarray(x) for x in arrays]
    if not a:
        raise ValueError("need at least one array to concatenate")
    if axis is None:
        a, axis = [x.ravel() for x in a], 0
    if not a[0].ndim:
        raise ValueError("zero-dimensional arrays cannot be concatenated")
    ax = _axis(axis, a[0].ndim)
    for i, x in enumerate(a):
        if x.ndim != a[0].ndim:
            raise ValueError(f"all the input arrays must have same number of dimensions, but the array at index 0 has {a[0].ndim} dimension(s) and the array at index {i} has {x.ndim} dimension(s)")
        for d in range(x.ndim):
            if d != ax and x.shape[d] != a[0].shape[d]:
                raise ValueError(f"all the input array dimensions except for the concatenation axis must match exactly, but along dimension {d}, the array at index 0 has size {a[0].shape[d]} and the array at index {i} has size {x.shape[d]}")
    t = result_type(*[x.dtype for x in a]) if dtype is None else globals_dtype(dtype)
    if t.num_ >= _US:
        t = _dt(t.num_, builtins.max(x.astype(t.type).dtype.itemsize for x in a))
    s = list(a[0].shape)
    s[ax] = builtins.sum(x.shape[ax] for x in a)
    r = empty(s, t) if out is None else out
    at = 0
    for x in a:
        n = x.shape[ax]
        r[(slice(None),) * ax + (slice(at, at + n),)] = x
        at += n
    return r


concat = concatenate


def stack(arrays, axis=0, out=None, *, dtype=None, casting="same_kind"):
    a = [asarray(x) for x in arrays]
    if not a:
        raise ValueError("need at least one array to stack")
    if len({x.shape for x in a}) != 1:
        raise ValueError("all input arrays must have the same shape")
    ax = _axis(axis, a[0].ndim + 1)
    return concatenate([expand_dims(x, ax) for x in a], ax, out, dtype=dtype)


def vstack(tup, *, dtype=None, casting="same_kind"): return concatenate([atleast_2d(x) for x in tup], 0, dtype=dtype)


def hstack(tup, *, dtype=None, casting="same_kind"):
    a = [atleast_1d(x) for x in tup]
    return concatenate(a, 0 if a and a[0].ndim == 1 else 1, dtype=dtype)


def dstack(tup): return concatenate([atleast_3d(x) for x in tup], 2)
def column_stack(tup): return concatenate([x.reshape(-1, 1) if x.ndim < 2 else x for x in map(asarray, tup)], 1)


def block(arrays):
    def depth(x): return 1 + builtins.max(map(depth, x)) if isinstance(x, list) else 0
    n = depth(arrays)

    def go(x, d):
        if isinstance(x, list):
            return concatenate([go(y, d + 1) for y in x], axis=-(n - d))
        x = asarray(x)
        return x.reshape((1,) * (n - x.ndim) + x.shape) if x.ndim < n else x
    return go(arrays, 0)


def array_split(ary, indices_or_sections, axis=0):
    a = asarray(ary)
    n = a.shape[axis]
    if hasattr(indices_or_sections, "__len__"):
        cuts = [0] + [int(i) for i in indices_or_sections] + [n]
    else:
        k = int(indices_or_sections)
        if k <= 0:
            raise ValueError("number sections must be larger than 0.")
        q, r = builtins.divmod(n, k)
        cuts = [0]
        for i in range(k):
            cuts.append(cuts[-1] + q + (i < r))
    s = swapaxes(a, axis, 0)
    return [swapaxes(s[i:j], axis, 0) for i, j in zip(cuts, cuts[1:])]


def split(ary, indices_or_sections, axis=0):
    a = asarray(ary)
    if not hasattr(indices_or_sections, "__len__") and a.shape[axis] % indices_or_sections:
        raise ValueError("array split does not result in an equal division")
    return array_split(a, indices_or_sections, axis)


def hsplit(a, i): return split(a, i, 1 if asarray(a).ndim > 1 else 0)
def vsplit(a, i): return split(a, i, 0)
def dsplit(a, i): return split(a, i, 2)


def unstack(x, /, *, axis=0): return tuple(moveaxis(asarray(x), axis, 0))


def tile(A, reps):
    a = asarray(A)
    reps = _shape(reps)
    n = builtins.max(a.ndim, len(reps))
    reps, a = (1,) * (n - len(reps)) + tuple(reps), a.reshape((1,) * (n - a.ndim) + a.shape)
    for ax, r in enumerate(reps):
        if r != 1:
            a = concatenate([a] * r, ax) if r else take(a, arange(0), ax)
    return a.copy()


def repeat(a, repeats, axis=None):
    a = asarray(a)
    if axis is None:
        a, axis = a.ravel(), 0
    n, r = a.shape[_axis(axis, a.ndim)], asarray(repeats)
    if r.size == 1:
        idx = (arange(n * r.item()) // builtins.max(r.item(), 1))
    else:
        if r.size != n:
            raise ValueError(f"operands could not be broadcast together with shape ({n},) ({r.size},)")
        idx = array([i for i, k in enumerate(r.tolist()) for _ in range(k)], int64)
    return take(a, idx, axis)


def resize(a, new_shape):
    a, s = asarray(a).ravel(), _shape(new_shape)
    n = math.prod(s)
    if not a.size:
        return zeros(s, a.dtype)
    return a[arange(n) % a.size].reshape(s)


def flip(m, axis=None):
    m = asarray(m)
    ax = range(m.ndim) if axis is None else [_axis(x, m.ndim) for x in (axis if isinstance(axis, tuple) else (axis,))]
    return m[tuple(slice(None, None, -1) if i in ax else slice(None) for i in range(m.ndim))]


def flipud(m): return flip(m, 0)
def fliplr(m): return flip(m, 1)


def rot90(m, k=1, axes=(0, 1)):
    m = asarray(m)
    k %= 4
    if k == 0:
        return m[:]
    if k == 2:
        return flip(flip(m, axes[0]), axes[1])
    return swapaxes(flip(m, axes[1]), *axes) if k == 1 else flip(swapaxes(m, *axes), axes[1])


def roll(a, shift, axis=None):
    a = asarray(a)
    if axis is None:
        return roll(a.ravel(), shift, 0).reshape(a.shape)
    for s, x in zip(*[(v if isinstance(v, (tuple, list)) else (v,)) for v in (shift, axis)]):
        n = a.shape[x]
        a = take(a, (arange(n) - s) % n if n else arange(0), x)
    return a.copy()


def delete(arr, obj, axis=None):
    a = asarray(arr)
    if axis is None:
        a, axis = a.ravel(), 0
    axis = _axis(axis, a.ndim)
    n = a.shape[axis]
    keep = ones(n, bool)
    if isinstance(obj, (int, integer)) and not -n <= obj < n:
        raise IndexError(f"index {obj} is out of bounds for axis {axis} with size {n}")
    k = asarray(obj) if not isinstance(obj, slice) else obj
    keep[k if isinstance(k, slice) or k.dtype.kind == "b" else k.astype(int64)] = False
    return a[(slice(None),) * axis + (keep,)]


def insert(arr, obj, values, axis=None):
    a = asarray(arr)
    if axis is None:
        a, axis = a.ravel(), 0
    axis = _axis(axis, a.ndim)
    n = a.shape[axis]
    a = moveaxis(a, axis, 0)
    idx = arange(n)[obj] if isinstance(obj, slice) else asarray(obj)
    v = asarray(values).astype(a.dtype) if a.dtype.num_ < _US else asarray(values)
    if idx.ndim == 0 or idx.size == 1:
        i = int(idx.reshape(-1)[0])
        if not -n <= i <= n:
            raise IndexError(f"index {i} is out of bounds for axis {axis} with size {n}")
        i = i + n if i < 0 else i
        if not idx.ndim and a.ndim > 1 and v.ndim:
            v = moveaxis(v.reshape((1,) * (a.ndim - v.ndim) + v.shape), axis, 0) if v.ndim == a.ndim else v[newaxis]
        k = v.shape[0] if v.ndim == a.ndim else 1
        new = broadcast_to(v, (k,) + a.shape[1:])
        return moveaxis(concatenate((a[:i], new, a[i:])), 0, axis)
    idx = where(idx < 0, idx + n, idx)
    order = idx.argsort()
    at = idx.copy()
    at[order] = idx[order] + arange(len(idx))
    r = empty((n + len(idx),) + a.shape[1:], a.dtype)
    old = ones(len(r), bool)
    old[at] = False
    r[at], r[old] = v, a
    return moveaxis(r, 0, axis)


def append(arr, values, axis=None):
    a, v = asarray(arr), asarray(values)
    return concatenate((a.ravel(), v.ravel())) if axis is None else concatenate((a, v), axis)


def pad(array, pad_width, mode="constant", **kw):
    extra = [k for k in kw if k != "constant_values" or mode != "constant"]
    if extra:
        raise NotImplementedError(f"np.pad option {extra[0]!r} is not supported by Viper with mode {mode!r}")
    a = asarray(array)
    w = pad_width
    if isinstance(w, dict):
        w = [w.get(i, w.get(i - a.ndim, (0, 0))) for i in range(a.ndim)]
        w = [(x, x) if isinstance(x, int) else x for x in w]
    w = broadcast_to(asarray(w), (a.ndim, 2)).tolist()
    c = broadcast_to(asarray(kw.get("constant_values", 0)), (a.ndim, 2)).tolist() if mode == "constant" else None
    for ax, (lo, hi) in enumerate(w):
        n = a.shape[ax]
        if mode in ("edge", "reflect", "symmetric", "wrap"):
            i = arange(-lo, n + hi)
            if mode == "edge":
                i = clip(i, 0, n - 1)
            elif mode == "wrap":
                i = i % n
            elif mode == "symmetric":
                i = i % (2 * n)
                i = where(i >= n, 2 * n - 1 - i, i)
            elif n > 1:
                i = i % (2 * n - 2)
                i = where(i >= n, 2 * n - 2 - i, i)
            else:
                i = i * 0
            a = take(a, i, ax)
            continue

        def side(k, first):
            s = list(a.shape)
            s[ax] = k
            if mode == "constant":
                return full(s, c[ax][0 if first else 1], a.dtype)
            if mode == "empty":
                return empty(s, a.dtype)
            f = {"mean": mean, "maximum": amax, "minimum": amin, "median": median}.get(mode)
            if f is None:
                raise NotImplementedError(f"np.pad mode {mode!r} is not supported by Viper")
            v = f(a, axis=ax, keepdims=True)
            return broadcast_to(rint(v) if a.dtype.kind in "iu" else v, s).astype(a.dtype)
        a = concatenate((side(lo, True), a, side(hi, False)), ax)
    return a


# ---- choosing elements ----
def nonzero(a): return asarray(a).nonzero()
def flatnonzero(a): return asarray(a).ravel().nonzero()[0]
def argwhere(a):
    a = asarray(a)
    return stack(a.nonzero(), 1) if a.ndim else empty((int(bool(a)), 0), int64)
def count_nonzero(a, axis=None, *, keepdims=False):
    r = _run(_ADD, "add", asarray(a).astype(bool), axis, None, None, keepdims)
    return r.item() if isinstance(r, generic) else r


def where(condition, x=None, y=None, /):
    if x is None and y is None:
        return asarray(condition).nonzero()
    if x is None or y is None:
        raise ValueError("either both or neither of x and y should be given")
    return _nd.where(condition, x, y)


def take(a, indices, axis=None, out=None, mode="raise"):
    a, i = asarray(a), asarray(indices)
    if i.size == 0 and i.dtype.kind == "f":
        i = i.astype(int64)
    if axis is None:
        a, axis = a.ravel(), 0
    n = a.shape[_axis(axis, a.ndim)]
    if mode == "wrap":
        i = i % n
    elif mode == "clip":
        i = clip(i, 0, n - 1)
    return _out(asarray(a[(slice(None),) * _axis(axis, a.ndim) + (i,)]), out)


def _along(a, indices, axis):
    ax = _axis(axis, a.ndim)
    g = [arange(n).reshape((1,) * d + (-1,) + (1,) * (a.ndim - 1 - d)) for d, n in enumerate(a.shape)]
    g[ax] = indices
    return tuple(g)


def take_along_axis(arr, indices, axis=-1):
    if axis is None:
        return asarray(arr).ravel()[indices]
    return asarray(arr)[_along(asarray(arr), asarray(indices), axis)]


def put_along_axis(arr, indices, values, axis): arr[_along(arr, asarray(indices), axis)] = values
def put(a, ind, v, mode="raise"): a.put(ind, v, mode)
def putmask(a, mask, values):
    m = asarray(mask)
    a[m] = resize(values, a.shape)[m]
def place(arr, mask, vals): arr[asarray(mask).astype(bool)] = resize(vals, count_nonzero(mask))
def extract(condition, arr): return asarray(arr).ravel()[asarray(condition).ravel().astype(bool)]


def compress(condition, a, axis=None, out=None):
    a = asarray(a)
    if axis is None:
        a, axis = a.ravel(), 0
    return take(a, flatnonzero(condition), axis, out)


def choose(a, choices, out=None, mode="raise"):
    a = asarray(a)
    b = broadcast_arrays(a, *choices)
    i = b[0]
    if mode == "raise" and i.size and (i.max() >= len(choices) or i.min() < 0):
        raise ValueError("invalid entry in choice array")
    r = empty(i.shape, result_type(*[asarray(c).dtype for c in choices]))
    for k in range(len(choices)):
        m = i == k
        r[m] = b[k + 1][m]
    return _out(r, out)


def select(condlist, choicelist, default=0):
    if len(condlist) != len(choicelist):
        raise ValueError("list of cases must be same length as list of conditions")
    r = asarray(default)
    t = result_type(*[asarray(c).dtype for c in choicelist], default)
    for c, v in zip(condlist[::-1], choicelist[::-1]):
        r = where(c, v, r)
    return r.astype(t)


def piecewise(x, condlist, funclist, *args, **kw):
    x = asarray(x)
    if not isinstance(condlist, (list, tuple)) and not (isinstance(condlist, ndarray) and condlist.ndim > x.ndim):
        condlist = [condlist]
    conds = [asarray(c) for c in condlist]
    if len(funclist) == len(conds) + 1:
        rest = ones(x.shape, bool)
        for c in conds:
            rest = rest & ~c
        conds.append(rest)
    y = zeros(x.shape, x.dtype)
    for c, f in zip(conds, funclist):
        y[c] = f(x[c], *args, **kw) if callable(f) else f
    return y


def ravel_multi_index(multi_index, dims, mode="raise", order="C"):
    r = 0
    for i, n in zip(multi_index, _shape(dims)):
        i = asarray(i)
        if mode == "raise" and ((i < 0) | (i >= n)).any():
            raise ValueError("invalid entry in coordinates array")
        r = r * n + (i % n if mode == "wrap" else clip(i, 0, n - 1) if mode == "clip" else i)
    return r


def unravel_index(indices, shape, order="C"):
    shape = _shape(shape)
    if isinstance(indices, int):
        n = math.prod(shape)
        if not 0 <= indices < n:
            raise ValueError(f"index {indices} is out of bounds for array with size {n}")
        out = []
        for d in shape[::-1]:
            out.append(int64(indices % d))
            indices //= d
        return tuple(out[::-1])
    i, out = asarray(indices), []
    if i.size and (i.max() >= math.prod(shape) or i.min() < 0):
        raise ValueError(f"index {i.max()} is out of bounds for array with size {math.prod(shape)}")
    for d in shape[::-1]:
        out.append(i % d)
        i = i // d
    return tuple(out[::-1])


def diagonal(a, offset=0, axis1=0, axis2=1):
    a = asarray(a)
    if a.ndim < 2:
        raise ValueError("diag requires an array of at least two dimensions")
    a = moveaxis(a, (axis1, axis2), (-2, -1))
    n, m = a.shape[-2:]
    k = builtins.max(0, builtins.min(n + builtins.min(offset, 0), m - builtins.max(offset, 0)))
    s = a.strides
    r = _nd.view(a, a.shape[:-2] + (k,), s[:-2] + (s[-2] + s[-1],), (offset * s[-1] if offset > 0 else -offset * s[-2]) if k else 0)
    r.flags.writeable = False
    return r


def diag(v, k=0):
    v = asarray(v)
    if v.ndim == 2:
        return diagonal(v, k)
    if v.ndim != 1:
        raise ValueError("Input must be 1- or 2-d.")
    n = len(v) + builtins.abs(k)
    r = zeros((n, n), v.dtype)
    i = arange(len(v))
    r[i + builtins.max(0, -k), i + builtins.max(0, k)] = v
    return r


def diagflat(v, k=0): return diag(asarray(v).ravel(), k)
def trace(a, offset=0, axis1=0, axis2=1, dtype=None, out=None): return asarray(a).trace(offset, axis1, axis2, dtype, out)


def fill_diagonal(a, val, wrap=False):
    i = arange(builtins.min(a.shape))
    a[(i,) * a.ndim] = val if not ndim(val) else resize(val, len(i))


class ndenumerate:
    def __init__(self, a): self._a, self._i = asarray(a), iter(ndindex(*asarray(a).shape))
    def __iter__(self): return self
    def __next__(self):
        i = next(self._i)
        return i, self._a[i]


class ndindex:
    def __init__(self, *shape):
        import itertools
        if len(shape) == 1 and isinstance(shape[0], tuple):
            shape = shape[0]
        self._it = itertools.product(*[range(n) for n in shape])
    def __iter__(self): return self
    def __next__(self): return next(self._it)


def nditer(a, flags=None, op_flags=None):
    if flags:
        raise NotImplementedError("the flags of np.nditer are not supported by Viper")
    return (a[i + (Ellipsis,)] for i in ndindex(*a.shape)) if op_flags else iter(asarray(a).flat)


# ---- reductions and statistics ----
def _kw(k): return {a: b for a, b in k.items() if b is not _NoValue and b is not None}
def sum(a, axis=None, dtype=None, out=None, keepdims=False, initial=None, where=None): return asarray(a).sum(axis, dtype, out, keepdims, initial, where)
def prod(a, axis=None, dtype=None, out=None, keepdims=False, initial=None, where=None): return asarray(a).prod(axis, dtype, out, keepdims, initial, where)
def max(a, axis=None, out=None, keepdims=False, initial=None, where=None): return asarray(a).max(axis, out, keepdims, initial, where)
def min(a, axis=None, out=None, keepdims=False, initial=None, where=None): return asarray(a).min(axis, out, keepdims, initial, where)
amax, amin = max, min
def all(a, axis=None, out=None, keepdims=False, *, where=None): return asarray(a).all(axis, out, keepdims, where)
def any(a, axis=None, out=None, keepdims=False, *, where=None): return asarray(a).any(axis, out, keepdims, where)
def mean(a, axis=None, dtype=None, out=None, keepdims=False, *, where=None): return asarray(a).mean(axis, dtype, out, keepdims, where)
def std(a, axis=None, dtype=None, out=None, ddof=0, keepdims=False, **k): return asarray(a).std(axis, dtype, out, ddof, keepdims, **k)
def var(a, axis=None, dtype=None, out=None, ddof=0, keepdims=False, **k): return asarray(a).var(axis, dtype, out, ddof, keepdims, **k)
def ptp(a, axis=None, out=None, keepdims=False): return _out(asarray(subtract(max(a, axis, None, keepdims), min(a, axis, None, keepdims))), out)
def argmax(a, axis=None, out=None, *, keepdims=False): return asarray(a).argmax(axis, out, keepdims=keepdims)
def argmin(a, axis=None, out=None, *, keepdims=False): return asarray(a).argmin(axis, out, keepdims=keepdims)
def cumsum(a, axis=None, dtype=None, out=None): return asarray(a).cumsum(axis, dtype, out)
def cumprod(a, axis=None, dtype=None, out=None): return asarray(a).cumprod(axis, dtype, out)


def average(a, axis=None, weights=None, returned=False, *, keepdims=False):
    a = asarray(a)
    if weights is None:
        r = a.mean(axis, keepdims=keepdims)
        w = r * 0 + a.size / asarray(r).size
    else:
        w = asarray(weights)
        if w.shape != a.shape:
            if axis is None:
                raise TypeError("Axis must be specified when shapes of a and weights differ.")
            if w.ndim != 1 or w.shape[0] != a.shape[axis]:
                raise ValueError("Shape of weights must be consistent with shape of a along specified axis.")
            w = swapaxes(broadcast_to(w, (a.ndim - 1) * (1,) + w.shape), -1, axis)
        s = w.sum(axis, keepdims=keepdims)
        if any(s == 0):
            raise ZeroDivisionError("Weights sum to zero, can't be normalized")
        r = multiply(a, w, dtype=result_type(a.dtype, w.dtype, float64) if a.dtype.kind in "iub" else None).sum(axis, keepdims=keepdims) / s
        w = broadcast_to(w, a.shape).sum(axis) if w.shape != a.shape else s
    return (r, w) if returned else r


def _quantile(a, q, axis, method, keepdims):
    a = asarray(a)
    a = a if a.dtype.kind == "f" or method in ("lower", "higher", "nearest") else a.astype(float64)
    ax = axis
    if axis is None:
        x = a.ravel()
    elif isinstance(axis, tuple):
        keep = [i for i in range(a.ndim) if i not in [_axis(z, a.ndim) for z in axis]]
        x = a.transpose([z % a.ndim for z in axis] + keep).reshape((-1,) + tuple(a.shape[i] for i in keep))
    else:
        x = moveaxis(a, axis, 0)
    n = len(x)
    s = _nd.sort(x, 0, False)
    q = asarray(q, float64)

    def one(p):
        if method == "linear":
            v = p * (n - 1)
        elif method in ("lower", "higher", "nearest", "midpoint"):
            v = p * (n - 1)
            v = {"lower": math.floor(v), "higher": math.ceil(v), "nearest": builtins.round(v), "midpoint": (math.floor(v) + math.ceil(v)) / 2}[method]
        else:
            al = {"hazen": 0.5, "weibull": 0, "median_unbiased": 1 / 3, "normal_unbiased": 3 / 8}.get(method)
            if al is None:
                raise NotImplementedError(f"quantile method {method!r} is not supported by Viper")
            v = builtins.min(builtins.max(n * p + (al + p * (1 - al - al)) - 1, 0), n - 1)
        i = math.floor(v)
        lo, hi, t = s[i], s[builtins.min(i + 1, n - 1)], v - i
        if a.dtype.kind != "f":
            r = asarray(lo)
            return (r.reshape((1,) * a.ndim) if ax is None else expand_dims(r, ax)) if keepdims else r
        d = subtract(hi, lo)
        r = asarray(lo + d * t if t < 0.5 else hi - d * (1 - t))
        bad = isnan(s[-1])
        r = where(bad, nan, r) if any(bad) else r
        r = r.astype(a.dtype)
        if keepdims:
            r = r.reshape((1,) * a.ndim) if ax is None else expand_dims(r, ax)
        return r
    r = [one(p) for p in q.ravel().tolist()]
    return _nd.unbox(r[0]) if not q.ndim else stack(r).reshape(q.shape + r[0].shape)


def quantile(a, q, axis=None, out=None, overwrite_input=False, method="linear", keepdims=False):
    if ((asarray(q) < 0) | (asarray(q) > 1)).any():
        raise ValueError("Quantiles must be in the range [0, 1]")
    return _quantile(a, q, axis, method, keepdims)


def percentile(a, q, axis=None, out=None, overwrite_input=False, method="linear", keepdims=False):
    q = true_divide(q, 100)
    if any((asarray(q) < 0) | (asarray(q) > 1)):
        raise ValueError("Percentiles must be in the range [0, 100]")
    return _quantile(a, q, axis, method, keepdims)


def median(a, axis=None, out=None, overwrite_input=False, keepdims=False):
    a = asarray(a)
    x = a.ravel() if axis is None else moveaxis(a, axis, 0) if not isinstance(axis, tuple) else None
    if x is None:
        return _quantile(a, 0.5, axis, "linear", keepdims)
    n = len(x)
    if not n:
        warnings.warn("Mean of empty slice", RuntimeWarning, stacklevel=2)
        return float64(nan)
    s = _nd.sort(x, 0, False)
    r = asarray(s[n // 2 - (n % 2 == 0):n // 2 + 1]).mean(0)
    if a.dtype.kind == "f" and any(isnan(s[-1])):
        r = where(isnan(s[-1]), nan, r)[()]
    if keepdims:
        r = asarray(r).reshape((1,) * a.ndim) if axis is None else expand_dims(r, axis)
    return r


def _nanfix(a, v):
    a = asarray(a)
    m = isnan(a) if a.dtype.kind == "f" else zeros(a.shape, bool)
    return where(m, asarray(v, a.dtype), a), m


def nansum(a, axis=None, dtype=None, out=None, keepdims=False): return sum(_nanfix(a, 0)[0], axis, dtype, out, keepdims)
def nanprod(a, axis=None, dtype=None, out=None, keepdims=False): return prod(_nanfix(a, 1)[0], axis, dtype, out, keepdims)
def nancumprod(a, axis=None, dtype=None, out=None): return cumprod(_nanfix(a, 1)[0], axis, dtype, out)
def nancumsum(a, axis=None, dtype=None, out=None): return cumsum(_nanfix(a, 0)[0], axis, dtype, out)


def _nanextreme(a, axis, keepdims, f, big):
    a = asarray(a)
    if a.dtype.kind != "f":
        return f(a, axis, None, keepdims)
    r = f(_nanfix(a, big)[0], axis, None, keepdims)
    empty_ = all(isnan(a), axis, None, keepdims)
    if any(empty_):
        warnings.warn("All-NaN slice encountered" if axis is None else "All-NaN axis encountered", RuntimeWarning, stacklevel=3)
        r = where(empty_, asarray(nan, a.dtype), r)[()]
    return r


def nanmax(a, axis=None, out=None, keepdims=False): return _nanextreme(a, axis, keepdims, max, -inf)
def nanmin(a, axis=None, out=None, keepdims=False): return _nanextreme(a, axis, keepdims, min, inf)


def nanmean(a, axis=None, dtype=None, out=None, keepdims=False):
    x, m = _nanfix(a, 0)
    n = sum(~m, axis, keepdims=keepdims)
    if any(n == 0):
        warnings.warn("Mean of empty slice", RuntimeWarning, stacklevel=2)
    with errstate(divide="ignore", invalid="ignore"):
        r = true_divide(sum(x, axis, dtype or (float if x.dtype.kind in "biu" else None), keepdims=keepdims), n)
    return r.astype(x.dtype) if x.dtype.kind == "f" and dtype is None else r


def nanvar(a, axis=None, dtype=None, out=None, ddof=0, keepdims=False):
    x, m = _nanfix(a, 0)
    n = sum(~m, axis, keepdims=True)
    with errstate(divide="ignore", invalid="ignore"):
        d = where(m, 0, x - sum(x, axis, float if x.dtype.kind in "biu" else None, keepdims=True) / n)
        n = sum(~m, axis, keepdims=keepdims) - ddof
        if any(n <= 0):
            warnings.warn("Degrees of freedom <= 0 for slice.", RuntimeWarning, stacklevel=2)
        return where(n > 0, sum(d * d, axis, keepdims=keepdims) / n, nan)[()]


def nanstd(a, axis=None, dtype=None, out=None, ddof=0, keepdims=False): return sqrt(nanvar(a, axis, dtype, None, ddof, keepdims))
def _nanless(a, axis, f):
    a = asarray(a)
    if axis is None or a.ndim == 1:
        x = a.ravel()
        return f(x[~isnan(x)] if x.dtype.kind == "f" else x)
    return apply_along_axis(lambda r: _nanless(r, None, f), axis, a)
def nanmedian(a, axis=None): return _nanless(a, axis, median)
def nanpercentile(a, q, axis=None): return _nanless(a, axis, lambda x: percentile(x, q))
def nanquantile(a, q, axis=None): return _nanless(a, axis, lambda x: quantile(x, q))
def nanargmax(a, axis=None): return argmax(_nanfix(a, -inf)[0], axis)
def nanargmin(a, axis=None): return argmin(_nanfix(a, inf)[0], axis)


def nan_to_num(x, copy=True, nan=0.0, posinf=None, neginf=None):
    a = array(x) if copy else asarray(x)
    if a.dtype.kind == "f":
        i = finfo(a.dtype)
        m, p, q = isnan(a), isposinf(a), isneginf(a)
        a[m] = nan
        a[p] = i.max if posinf is None else posinf
        a[q] = i.min if neginf is None else neginf
    return a[()] if not a.ndim else a


def isposinf(x): return asarray(isinf(x)) & ~asarray(signbit(x)) if ndim(x) else bool_(isinf(x) and x > 0)
def isneginf(x): return asarray(isinf(x)) & asarray(signbit(x)) if ndim(x) else bool_(isinf(x) and x < 0)


def cov(m, y=None, rowvar=True, bias=False, ddof=None, fweights=None, aweights=None, *, dtype=None):
    x = array(m, float64, ndmin=2)
    if not rowvar and x.shape[0] != 1:
        x = x.T
    if y is not None:
        y = array(y, float64, ndmin=2)
        x = concatenate((x, y if rowvar or y.shape[0] == 1 else y.T), axis=0)
    ddof = (0 if bias else 1) if ddof is None else ddof
    x = x - x.mean(1, keepdims=True)
    n = x.shape[1] - ddof
    if n <= 0:
        warnings.warn("Degrees of freedom <= 0 for slice", RuntimeWarning, stacklevel=2)
        n = 0.0
    return (dot(x, x.T) * true_divide(1, n)).squeeze()[()]


def corrcoef(x, y=None, rowvar=True):
    c = cov(x, y, rowvar)
    if not ndim(c):
        return c / c
    d = sqrt(diag(c))
    return clip(c / d[:, None] / d[None, :], -1, 1)


def bincount(x, /, weights=None, minlength=0):
    x = asarray(x)
    if x.ndim != 1:
        raise ValueError("object too deep for desired array" if x.ndim > 1 else "object of too small depth for desired array")
    if x.size and x.min() < 0:
        raise ValueError("'list' argument must have no negative elements")
    n = builtins.max(minlength, int(x.max()) + 1 if x.size else 0)
    r = [0] * n if weights is None else [0.0] * n
    for i, w in zip(x.tolist(), [1] * x.size if weights is None else asarray(weights, float64).tolist()):
        r[i] += w
    return array(r, int64 if weights is None else float64)


def histogram_bin_edges(a, bins=10, range=None, weights=None):
    a = asarray(a).ravel()
    if ndim(bins) == 1:
        b = asarray(bins)
        if any(b[:-1] > b[1:]):
            raise ValueError("`bins` must increase monotonically, when an array")
        return b
    if range is not None:
        lo, hi = range
        if lo > hi:
            raise ValueError("max must be larger than min in range parameter.")
    else:
        lo, hi = (a.min(), a.max()) if a.size else (0, 1)
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    if isinstance(bins, str):
        n, s, p = a.size, float(ptp(a)) if a.size else 0, bins
        w = {"sqrt": lambda: s / math.sqrt(n), "sturges": lambda: s / (math.log2(n) + 1.0), "rice": lambda: s / (2.0 * n ** (1.0 / 3)),
             "scott": lambda: (24.0 * math.pi ** 0.5 / n) ** (1.0 / 3.0) * float(std(a)), "fd": lambda: 2.0 * float(subtract(*percentile(a, [75, 25]))) * n ** (-1.0 / 3.0)}
        if p == "auto":
            x, y = w["fd"](), w["sturges"]()
            width = builtins.min(x, y) if x else y
        elif p in w:
            width = w[p]()
        else:
            raise ValueError(f"{p!r} is not a valid estimator for `bins`")
        if a.dtype.kind in "iu" and width and width < 1:
            width = 1
        bins = math.ceil(s / width) if width else 1
    if bins < 1:
        raise ValueError("`bins` must be positive, when an integer")
    return linspace(lo, hi, int(bins) + 1)


def histogram(a, bins=10, range=None, density=None, weights=None):
    a = asarray(a)
    w = None if weights is None else asarray(weights).ravel()
    a = a.ravel()
    edges = histogram_bin_edges(a, bins, range, weights)
    i = searchsorted(edges, a, "right") - 1
    i = where(a == edges[-1], len(edges) - 2, i)
    ok = (i >= 0) & (i < len(edges) - 1) & (a <= edges[-1])
    n = bincount(i[ok], None if w is None else w[ok], len(edges) - 1)
    if w is not None and w.dtype.kind in "iu":
        n = n.astype(w.dtype)
    if density:
        return n / diff(edges) / n.sum(), edges
    return n, edges


def histogram2d(x, y, bins=10, range=None, density=None, weights=None):
    x, y = asarray(x), asarray(y)
    b = bins if isinstance(bins, (list, tuple)) and len(bins) == 2 else (bins, bins)
    r = range or (None, None)
    ex, ey = histogram_bin_edges(x, b[0], r[0]), histogram_bin_edges(y, b[1], r[1])
    i = where(x == ex[-1], len(ex) - 2, searchsorted(ex, x, "right") - 1)
    j = where(y == ey[-1], len(ey) - 2, searchsorted(ey, y, "right") - 1)
    ok = (i >= 0) & (i < len(ex) - 1) & (j >= 0) & (j < len(ey) - 1)
    h = bincount((i * (len(ey) - 1) + j)[ok], None if weights is None else asarray(weights)[ok], (len(ex) - 1) * (len(ey) - 1)).reshape(len(ex) - 1, len(ey) - 1).astype(float64)
    if density:
        h = h / h.sum() / diff(ex)[:, None] / diff(ey)[None, :]
    return h, ex, ey


def digitize(x, bins, right=False):
    b = asarray(bins)
    if len(b) > 1 and b[0] > b[-1]:
        return len(b) - searchsorted(b[::-1], x, "left" if not right else "right")
    return searchsorted(b, x, "right" if not right else "left")


# ---- sorting and sets ----
def sort(a, axis=-1, kind=None, order=None, stable=None):
    if order is not None:
        raise ValueError("Cannot specify order when the array has no fields.")
    a = asarray(a)
    return _nd.sort(a.ravel() if axis is None else a, 0 if axis is None else axis, False)
def argsort(a, axis=-1, kind=None, order=None, stable=None): return asarray(a).argsort(axis)
def partition(a, kth, axis=-1): return sort(a, axis)
def argpartition(a, kth, axis=-1): return argsort(a, axis)


def lexsort(keys, axis=-1):
    keys = [asarray(k) for k in keys]
    o = arange(len(keys[0]))
    for k in keys:
        o = o[k[o].argsort()]
    return o


def searchsorted(a, v, side="left", sorter=None):
    a = asarray(a)
    if sorter is not None:
        a = a[asarray(sorter)]
    if side not in ("left", "right"):
        raise ValueError(f"search side must be one of 'left' or 'right' (got '{side}')")
    return _nd.unbox(_nd.search(a, asarray(v), side == "right"))


def unique(ar, return_index=False, return_inverse=False, return_counts=False, axis=None, *, equal_nan=True, sorted=True):
    a = asarray(ar)
    shape_ = a.shape
    if axis is not None and a.ndim > 1:
        a = moveaxis(a, axis, 0)
        flat = a.reshape(len(a), -1)
        o = lexsort(flat.T[::-1]) if flat.shape[1] else arange(len(a))
        s = flat[o]
        new = concatenate(([True], (s[1:] != s[:-1]).any(1))) if len(a) else zeros(0, bool)
        r = moveaxis(a[o[new]], 0, axis)
        shape_ = (len(a),)
    else:
        a = a.ravel()
        o = a.argsort()
        s = a[o]
        new = concatenate(([True], s[1:] != s[:-1])) if a.size else zeros(0, bool)
        if equal_nan and a.dtype.kind == "f" and a.size and isnan(s[-1]):
            new = new & ~concatenate(([False], isnan(s[1:]) & isnan(s[:-1])))
        r = s[new]
    out = [r]
    if return_index:
        out.append(o[new])
    if return_inverse:
        inv = empty(len(o), int64)
        inv[o] = cumsum(new) - 1
        out.append(inv.reshape(shape_))
    if return_counts:
        at = append(flatnonzero(new), len(o))
        out.append(at[1:] - at[:-1])
    return out[0] if len(out) == 1 else tuple(out)


def unique_values(x): return unique(x, equal_nan=False)


def isin(element, test_elements, assume_unique=False, invert=False, *, kind=None):
    e, t = asarray(element), sort(asarray(test_elements).ravel())
    if not t.size:
        return zeros(e.shape, bool) ^ invert
    i = minimum(searchsorted(t, e), t.size - 1)
    r = t[i] == e
    return ~r if invert else r


in1d = isin


def intersect1d(ar1, ar2, assume_unique=False, return_indices=False):
    a, ia = unique(ar1, True)
    b, ib = unique(ar2, True)
    m = isin(a, b)
    return (a[m], ia[m], ib[isin(b, a)]) if return_indices else a[m]


def union1d(a, b): return unique(concatenate((asarray(a).ravel(), asarray(b).ravel())))
def setdiff1d(a, b, assume_unique=False):
    a = asarray(a).ravel() if assume_unique else unique(a)
    return a[isin(a, b, invert=True)]
def setxor1d(a, b, assume_unique=False):
    a, b = unique(a), unique(b)
    return sort(concatenate((a[~isin(a, b)], b[~isin(b, a)])))


# ---- arithmetic ----
def round(a, decimals=0, out=None): return asarray(a).round(decimals, out)
around = round
def fix(x, out=None): return trunc(x, out)
abs = absolute


def clip(a, a_min=_NoValue, a_max=_NoValue, out=None, *, min=_NoValue, max=_NoValue):
    lo = min if a_min is _NoValue else a_min
    hi = max if a_max is _NoValue else a_max
    r = asarray(a)
    if lo is not None and lo is not _NoValue:
        r = maximum(r, lo)
    if hi is not None and hi is not _NoValue:
        r = minimum(r, hi)
    return _out(asarray(r), out)


def diff(a, n=1, axis=-1, prepend=_NoValue, append=_NoValue):
    if n < 0:
        raise ValueError("order must be non-negative but got " + repr(n))
    a = asarray(a)
    if not a.ndim:
        raise ValueError("diff requires input that is at least one dimensional")
    ax, parts = _axis(axis, a.ndim), []
    for x in (prepend, a, append):
        if x is not _NoValue:
            x = asarray(x)
            parts.append(x if x.ndim else broadcast_to(x, a.shape[:ax] + (1,) + a.shape[ax + 1:]))
    if len(parts) > 1:
        a = concatenate(parts, ax)
    hi, lo = (slice(None),) * ax + (slice(1, None),), (slice(None),) * ax + (slice(None, -1),)
    for _ in range(n):
        a = not_equal(a[hi], a[lo]) if a.dtype.kind == "b" else a[hi] - a[lo]
    return a


def ediff1d(ary, to_end=None, to_begin=None):
    d = diff(asarray(ary).ravel())
    return concatenate([asarray(x).ravel() for x in (to_begin, d, to_end) if x is not None])


def gradient(f, *varargs, axis=None, edge_order=1):
    f = asarray(f)
    f = f if f.dtype.kind == "f" else f.astype(float64)
    axes = tuple(range(f.ndim)) if axis is None else tuple(_axis(x, f.ndim) for x in _shape(axis))
    dx = [1.0] * len(axes) if not varargs else list(varargs) * (len(axes) if len(varargs) == 1 else 1)
    out = []
    for ax, h in zip(axes, dx):
        x = moveaxis(f, ax, 0)
        if len(x) < edge_order + 1:
            raise ValueError("Shape of array too small to calculate a numerical gradient, at least (edge_order + 1) elements are required.")
        g = empty(x.shape, f.dtype)
        if ndim(h):
            h = diff(asarray(h)).astype(float64)
            if (h == h[0]).all():
                h = h[0]
        if ndim(h):
            h1, h2 = (v.reshape((-1,) + (1,) * (x.ndim - 1)) for v in (h[:-1], h[1:]))
            g[1:-1] = -h2 / (h1 * (h1 + h2)) * x[:-2] + (h2 - h1) / (h1 * h2) * x[1:-1] + h1 / (h2 * (h1 + h2)) * x[2:]
            a, b = h[0], h[-1]
        else:
            g[1:-1] = (x[2:] - x[:-2]) / (2.0 * h)
            a = b = h
        if edge_order == 1:
            g[0], g[-1] = (x[1] - x[0]) / a, (x[-1] - x[-2]) / b
        else:
            g[0], g[-1] = -1.5 / a * x[0] + 2.0 / a * x[1] - 0.5 / a * x[2], 0.5 / b * x[-3] - 2.0 / b * x[-2] + 1.5 / b * x[-1]
        out.append(moveaxis(g, 0, ax))
    return out[0] if len(out) == 1 else tuple(out)


def trapezoid(y, x=None, dx=1.0, axis=-1):
    y = moveaxis(asarray(y), axis, -1)
    d = dx if x is None else diff(asarray(x)) if asarray(x).ndim == 1 else moveaxis(diff(asarray(x), axis=axis), axis, -1)
    return (d * (y[..., 1:] + y[..., :-1]) / 2.0).sum(-1)


def interp(x, xp, fp, left=None, right=None, period=None):
    x, xp, fp = asarray(x, float64), asarray(xp, float64), asarray(fp, float64)
    if period is not None:
        x, xp = x % period, xp % period
        o = xp.argsort()
        xp, fp = xp[o], fp[o]
        xp, fp = concatenate((xp[-1:] - period, xp, xp[:1] + period)), concatenate((fp[-1:], fp, fp[:1]))
    if not len(xp):
        raise ValueError("array of sample points is empty")
    i = clip(searchsorted(xp, x, "right") - 1, 0, builtins.max(len(xp) - 2, 0))
    j = minimum(i + 1, len(xp) - 1)
    with errstate(divide="ignore", invalid="ignore"):
        r = (fp[j] - fp[i]) / (xp[j] - xp[i]) * (x - xp[i]) + fp[i]
    r = where(x == xp[j], fp[j], r)
    r = where(x < xp[0], fp[0] if left is None else left, where(x > xp[-1], fp[-1] if right is None else right, r))
    return _nd.unbox(where(isnan(x), x, r))


def convolve(a, v, mode="full"):
    a, v = atleast_1d(a), atleast_1d(v)
    if not len(a) or not len(v):
        raise ValueError("a cannot be empty" if not len(a) else "v cannot be empty")
    if len(v) > len(a):
        a, v = v, a
    n, m = len(a), len(v)
    r = zeros(n + m - 1, result_type(a.dtype, v.dtype))
    for i, x in enumerate(v):
        r[i:i + n] += a * x
    if mode == "same":
        return r[(m - 1) // 2:(m - 1) // 2 + n]
    if mode == "valid":
        return r[m - 1:n]
    if mode != "full":
        raise ValueError(f"mode must be one of 'valid', 'same', or 'full' (got {mode!r})")
    return r


def correlate(a, v, mode="valid"):
    a, v = atleast_1d(a), atleast_1d(v)
    if len(v) > len(a):
        return convolve(v, a[::-1], mode)[::-1]
    return convolve(a, v[::-1], mode)


def sinc(x):
    y = pi * where(asarray(x) == 0, 1.0e-20, x)
    return sin(y) / y


def unwrap(p, discont=None, axis=-1, *, period=6.283185307179586):
    p = asarray(p)
    d = diff(p, axis=axis)
    h = period / 2
    m = (d + h) % period - h
    m = where((m == -h) & (d > 0), h, m)
    c = where(absolute(d) < (h if discont is None else discont), 0, m - d)
    r = p.astype(float64)
    k = (slice(None),) * _axis(axis, p.ndim) + (slice(1, None),)
    r[k] = p[k] + cumsum(c, axis)
    return r


def i0(x): raise NotImplementedError("np.i0 is not supported by Viper")


# ---- products ----
def dot(a, b, out=None):
    a, b = asarray(a), asarray(b)
    if not a.ndim or not b.ndim:
        return _out(asarray(multiply(a, b)), out)
    if b.ndim > 2 or (a.ndim > 2 and b.ndim > 1):
        r = tensordot(a, b, axes=((a.ndim - 1,), (b.ndim - 2,)))
        return _out(asarray(r), out)
    if a.shape[-1] != b.shape[-2 if b.ndim > 1 else 0]:
        raise ValueError(f"shapes {_dims(a)} and {_dims(b)} not aligned: {a.shape[-1]} (dim {a.ndim - 1}) != {b.shape[-2 if b.ndim > 1 else 0]} (dim {builtins.max(b.ndim - 2, 0)})")
    return _out(_nd.matmul(a, b), out)


def _dims(a): return "(" + ",".join(map(str, a.shape)) + ("," if a.ndim == 1 else "") + ")"


def inner(a, b, /):
    a, b = asarray(a), asarray(b)
    if not a.ndim or not b.ndim:
        return multiply(a, b)
    if a.shape[-1] != b.shape[-1]:
        raise ValueError(f"shapes {_dims(a)} and {_dims(b)} not aligned: {a.shape[-1]} (dim {a.ndim - 1}) != {b.shape[-1]} (dim {b.ndim - 1})")
    return tensordot(a, b, axes=((-1,), (-1,)))


def outer(a, b, out=None): return multiply(asarray(a).ravel()[:, newaxis], asarray(b).ravel()[newaxis, :], out)
def vdot(a, b, /): return dot(asarray(a).ravel(), asarray(b).ravel())
def vecdot(a, b, /, axis=-1): return (asarray(a) * asarray(b)).sum(axis)


def tensordot(a, b, axes=2):
    a, b = asarray(a), asarray(b)
    if isinstance(axes, int):
        x, y = list(range(a.ndim - axes, a.ndim)), list(range(axes))
    else:
        x, y = (list(v) if hasattr(v, "__iter__") else [v] for v in axes)
    x, y = [i % a.ndim for i in x], [i % b.ndim for i in y]
    if [a.shape[i] for i in x] != [b.shape[i] for i in y]:
        raise ValueError("shape-mismatch for sum")
    p, q = [i for i in range(a.ndim) if i not in x], [i for i in range(b.ndim) if i not in y]
    n = math.prod(a.shape[i] for i in x)
    r = _nd.matmul(a.transpose(p + x).reshape(-1, n) if a.size else a.reshape(math.prod(a.shape[i] for i in p), n), b.transpose(y + q).reshape(n, -1 if b.size else math.prod(b.shape[i] for i in q)))
    return _nd.unbox(r.reshape([a.shape[i] for i in p] + [b.shape[i] for i in q]))


def cross(a, b, axisa=-1, axisb=-1, axisc=-1, axis=None):
    if axis is not None:
        axisa = axisb = axisc = axis
    a, b = moveaxis(asarray(a), axisa, -1), moveaxis(asarray(b), axisb, -1)
    if a.shape[-1] != 3 or b.shape[-1] != 3:
        raise ValueError("Both input arrays must be (arrays of) 3-dimensional vectors, but they are 2-dimensional instead." if a.shape[-1] == 2 else
                         "incompatible dimensions for cross product\n(dimension must be 2 or 3)")
    x, y = (a[..., 0], a[..., 1], a[..., 2]), (b[..., 0], b[..., 1], b[..., 2])
    return moveaxis(stack([asarray(x[1] * y[2] - x[2] * y[1]), asarray(x[2] * y[0] - x[0] * y[2]), asarray(x[0] * y[1] - x[1] * y[0])], -1), -1, axisc)


def kron(a, b):
    a, b = asarray(a), asarray(b)
    n = builtins.max(a.ndim, b.ndim)
    a, b = a.reshape((1,) * (n - a.ndim) + a.shape), b.reshape((1,) * (n - b.ndim) + b.shape)
    r = a.reshape([v for s in a.shape for v in (s, 1)]) * b.reshape([v for s in b.shape for v in (1, s)])
    return r.reshape([s * t for s, t in zip(a.shape, b.shape)])


def einsum(subscripts, *operands, out=None, optimize=False):
    if not isinstance(subscripts, str):
        raise NotImplementedError("einsum with index lists is not supported by Viper")
    ops = [asarray(x) for x in operands]
    s = subscripts.replace(" ", "")
    left, arrow, right = s.partition("->")
    terms = left.split(",")
    if len(terms) != len(ops):
        raise ValueError("more operands provided to einstein sum function than specified in the subscripts string" if len(ops) > len(terms) else
                         "fewer operands provided to einstein sum function than specified in the subscripts string")
    spare = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in s]
    dots = ""
    for t, x in zip(terms, ops):
        if "..." in t:
            n = x.ndim - len(t) + 3
            dots = "".join(spare[:builtins.max(len(dots), n)]) if n > len(dots) else dots
    full_ = []
    for t, x in zip(terms, ops):
        if "..." in t:
            n = x.ndim - len(t) + 3
            t = t.replace("...", dots[len(dots) - n:] if n else "")
        if len(t) != x.ndim:
            raise ValueError(f"einstein sum subscripts string contains too many subscripts for operand {len(full_)}" if len(t) > x.ndim else
                             "operand has more dimensions than subscripts given in einstein sum, but no '...' ellipsis provided to broadcast the extra dimensions.")
        full_.append(t)
    if arrow:
        right = right.replace("...", dots)
    else:
        every = "".join(full_)
        right = dots + "".join(sorted_(c for c in set(every) if every.count(c) == 1 and c not in dots))
    dims, parts = {}, []
    for t, x in zip(full_, ops):
        while len(set(t)) != len(t):                    # repeated index: take the diagonal
            c = next(c for c in t if t.count(c) > 1)
            i = t.index(c)
            j = t.index(c, i + 1)
            x = diagonal(x, 0, i, j)
            t = t[:i] + t[i + 1:j] + t[j + 1:] + c
        for c, n in zip(t, x.shape):
            if dims.get(c, 1) != 1 and n not in (1, dims[c]):
                raise ValueError(f"operands could not be broadcast together with remapped shapes [original->remapped]: {c}")
            dims[c] = builtins.max(n, dims.get(c, 1))
        parts.append((t, x))
    t, x = parts[0]
    for i, (u, y) in enumerate(parts[1:]):
        later = set(right).union(*[p[0] for p in parts[i + 2:]])
        gone = [c for c in t if c in u and c not in later and x.shape[t.index(c)] == y.shape[u.index(c)]]
        both = [c for c in t if c in u and c in later]
        if gone and not both:
            x = asarray(tensordot(x, y, ([t.index(c) for c in gone], [u.index(c) for c in gone])))
            t = "".join(c for c in t if c not in gone) + "".join(c for c in u if c not in gone)
        else:
            w = t + "".join(c for c in u if c not in t)
            y = y.transpose([u.index(c) for c in w if c in u]).reshape([y.shape[u.index(c)] if c in u else 1 for c in w])
            x, t = asarray(x.reshape(x.shape + (1,) * (len(w) - len(t))) * y), w
            drop = tuple(k for k, c in enumerate(t) if c not in later)
            if drop:
                x, t = asarray(x.sum(drop)), "".join(c for c in t if c in later)
    drop = tuple(k for k, c in enumerate(t) if c not in right)
    if drop:
        x, t = asarray(x.sum(drop)), "".join(c for c in t if c in right)
    return _out(x.transpose([t.index(c) for c in right]) if right else x, out)


sorted_ = builtins.sorted


# ---- functions over arrays ----
def apply_along_axis(func1d, axis, arr, *args, **kwargs):
    a = asarray(arr)
    x = moveaxis(a, axis, -1)
    if not x.size:
        raise ValueError("Cannot apply_along_axis when any iteration dimensions are 0")
    out = [asarray(func1d(x[i], *args, **kwargs)) for i in ndindex(*x.shape[:-1])]
    r = stack(out).reshape(x.shape[:-1] + out[0].shape)
    n = out[0].ndim
    lead, ax = len(x.shape) - 1, _axis(axis, a.ndim)
    return _nd.unbox(r.transpose(list(range(ax)) + list(range(lead, lead + n)) + list(range(ax, lead))))


def apply_over_axes(func, a, axes):
    r = asarray(a)
    for ax in _shape(axes):
        v = asarray(func(r, ax))
        r = v if v.ndim == r.ndim else expand_dims(v, ax)
    return r


class vectorize:
    def __init__(self, pyfunc, otypes=None, doc=None, excluded=None, cache=False, signature=None):
        if signature is not None:
            raise NotImplementedError("np.vectorize signatures are not supported by Viper")
        self.pyfunc, self.otypes, self.excluded = pyfunc, otypes, excluded or set()
        self.__name__ = getattr(pyfunc, "__name__", "vectorize")

    def __call__(self, *args, **kwargs):
        a = broadcast_arrays(*args)
        if not a[0].size and self.otypes is None:
            raise ValueError("cannot call `vectorize` on size 0 inputs unless `otypes` is set")
        v = [self.pyfunc(*[x[i] for x in a], **kwargs) for i in ndindex(*a[0].shape)]
        if v and isinstance(v[0], tuple):
            return tuple(array(list(c)).reshape(a[0].shape) for c in zip(*v))
        r = array(v, None if self.otypes is None else self.otypes[0] if not isinstance(self.otypes, str) else self.otypes[0])
        return _nd.unbox(r.reshape(a[0].shape))


def frompyfunc(func, nin, nout, *, identity=None):
    f = vectorize(func, [object] if nout == 1 else None)
    return f


# ---- comparisons ----
def array_equal(a1, a2, equal_nan=False):
    a, b = asarray(a1), asarray(a2)
    if a.shape != b.shape:
        return False
    r = a == b
    if equal_nan and a.dtype.kind == "f" and b.dtype.kind == "f":
        r = r | (isnan(a) & isnan(b))
    return bool(all(r))


def array_equiv(a, b):
    try:
        x = broadcast_arrays(a, b)
    except ValueError:
        return False
    return bool((x[0] == x[1]).all())


def isclose(a, b, rtol=1e-05, atol=1e-08, equal_nan=False):
    a, b = asarray(a), asarray(b)
    if b.dtype.kind != "f":
        b = b.astype(float64)
    with errstate(invalid="ignore"):
        r = (asarray(less_equal(absolute(a - b), atol + rtol * absolute(b))) & isfinite(b)) | (a == b)
        if equal_nan:
            r = r | (isnan(a) & isnan(b))
    return _nd.unbox(asarray(r))


def allclose(a, b, rtol=1e-05, atol=1e-08, equal_nan=False): return bool(all(isclose(a, b, rtol, atol, equal_nan)))
def isscalar(x): return isinstance(x, (generic, int, float, str, bytes, bool))
def iterable(y):
    try:
        iter(y)
    except TypeError:
        return False
    return True
def isreal(x): return ones(shape(x), bool)[()]
def iscomplex(x): return zeros(shape(x), bool)[()]
def isrealobj(x): return True
def iscomplexobj(x): return False
def real(x): return asarray(x)[()]
def imag(x): return zeros_like(x)[()]
def shares_memory(a, b, **k): raise NotImplementedError("np.shares_memory is not supported by Viper")
def may_share_memory(a, b, **k):
    def root(x): return x if x.base is None else x.base
    return root(a) is root(b)


# ---- polynomials ----
def polyval(p, x):
    y = zeros_like(asarray(x))
    for c in asarray(p):
        y = y * x + c
    return y[()] if isinstance(y, ndarray) and not y.ndim else y


def poly(seq):
    a = atleast_1d(seq)
    if a.ndim == 2:
        a = linalg.eigvals(a)
    r = ones(1, float64)
    for z in a:
        r = convolve(r, array([1, -z], float64))
    return r


def polyfit(x, y, deg, rcond=None, full=False, w=None, cov=False):
    x, y = asarray(x, float64) + 0.0, asarray(y, float64) + 0.0
    lhs, rhs = vander(x, deg + 1), y
    if w is not None:
        w = asarray(w, float64)
        lhs, rhs = lhs * w[:, None], rhs * (w if y.ndim == 1 else w[:, None])
    scale = sqrt((lhs * lhs).sum(0))
    c, res, rank, s = linalg.lstsq(lhs / scale, rhs, len(x) * finfo(float64).eps if rcond is None else rcond)
    c = (c.T / scale).T
    return (c, res, rank, s, rcond) if full else c


def polyadd(a, b):
    a, b = atleast_1d(a), atleast_1d(b)
    n = builtins.max(len(a), len(b))
    return concatenate((zeros(n - len(a), a.dtype), a)) + concatenate((zeros(n - len(b), b.dtype), b))
def polysub(a, b): return polyadd(a, negative(atleast_1d(b)))
def polymul(a, b): return convolve(a, b)
def polyder(p, m=1):
    p = asarray(p)
    for _ in range(m):
        p = p[:-1] * arange(len(p) - 1, 0, -1)
    return p
def polyint(p, m=1, k=None):
    p = asarray(p)
    for _ in range(m):
        p = concatenate((p / arange(len(p), 0, -1), [0.0]))
    return p


# ---- text files ----
def loadtxt(fname, dtype=float, comments="#", delimiter=None, converters=None, skiprows=0, usecols=None, unpack=False, ndmin=0, encoding=None, max_rows=None, *, quotechar=None, like=None):
    lines_ = fname if not isinstance(fname, str) and not hasattr(fname, "__fspath__") else open(fname, encoding=encoding or "utf-8")
    rows, t = [], globals_dtype(dtype)
    conv = {"f": float, "i": int, "u": int, "b": lambda s: bool(int(s))}.get(t.kind, str)
    for n, line in enumerate(lines_):
        if n < skiprows:
            continue
        if isinstance(line, bytes):
            line = line.decode(encoding or "latin1")
        if comments is not None:
            line = line.split(comments)[0]
        line = line.strip("\r\n") if delimiter else line.strip()
        if not line.strip():
            continue
        cells = [c.strip() for c in line.split(delimiter)]
        if usecols is not None:
            cells = [cells[i] for i in _shape(usecols)]
        if rows and len(cells) != len(rows[0]):
            raise ValueError(f"the number of columns changed from {len(rows[0])} to {len(cells)} at row {len(rows) + 1}; use `usecols` to select a subset and avoid this error")
        try:
            rows.append([(converters.get(i, conv) if isinstance(converters, dict) else converters or conv)(c) for i, c in enumerate(cells)])
        except ValueError:
            bad = next(i for i, c in enumerate(cells) if not _parses(conv, c))
            raise ValueError(f"could not convert string {cells[bad]!r} to {t} at row {len(rows)}, column {bad + 1}.") from None
        if max_rows is not None and len(rows) >= max_rows:
            break
    if lines_ is not fname:
        lines_.close()
    a = array(rows, dtype) if rows else empty((0,), dtype)
    if a.ndim > ndmin:
        a = a.squeeze()
    while a.ndim < ndmin:
        a = atleast_1d(a) if ndmin == 1 else atleast_2d(a).T
    return a.T if unpack else a


def _parses(f, s):
    try:
        f(s)
        return True
    except ValueError:
        return False


def genfromtxt(fname, dtype=float, comments="#", delimiter=None, skip_header=0, filling_values=nan, usecols=None):
    def num(s):
        try:
            return float(s)
        except ValueError:
            return filling_values
    return loadtxt(fname, dtype, comments, delimiter, num, skip_header, usecols)


def savetxt(fname, X, fmt="%.18e", delimiter=" ", newline="\n", header="", footer="", comments="# ", encoding=None):
    x = asarray(X)
    if x.ndim < 2:
        x = x.reshape(-1, 1)
    out = []
    if header:
        out.append(comments + header.replace("\n", "\n" + comments))
    n = x.shape[1]
    row = fmt if isinstance(fmt, str) and fmt.count("%") > 1 else delimiter.join([fmt] * n if isinstance(fmt, str) else fmt)
    for r in x.tolist():
        out.append(row % tuple(r))
    if footer:
        out.append(comments + footer.replace("\n", "\n" + comments))
    s = "".join(line + newline for line in out)
    if hasattr(fname, "write"):
        try:
            fname.write(s)
        except TypeError:
            fname.write(s.encode(encoding or "latin1"))
    else:
        with open(fname, "w", encoding=encoding or "latin1", newline="") as f:
            f.write(s)


def _npy(a):
    a = asarray(a)
    if a.dtype.kind == "O":
        raise ValueError("Object arrays cannot be saved when allow_pickle=False")
    h = f"{{'descr': {a.dtype.str!r}, 'fortran_order': False, 'shape': {a.shape}, }}".encode()
    h += b" " * (63 - (10 + len(h)) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + len(h).to_bytes(2, "little") + h + a.tobytes()


def _read_npy(data):
    if data[:6] != b"\x93NUMPY":
        raise ValueError("Cannot load file containing pickled data when allow_pickle=False")
    k = 2 if data[6] == 1 else 4
    n = int.from_bytes(data[8:8 + k], "little")
    h = data[8 + k:8 + k + n].decode("latin1")

    def field(key):
        s = h[h.index(f"'{key}':") + len(key) + 3:].lstrip()
        return s[1:s.index("'", 1)] if s[0] == "'" else s[1:s.index(")")] if s[0] == "(" else s.split(",")[0].strip()
    shape_ = tuple(int(x) for x in field("shape").split(",") if x.strip())
    count = 1
    for x in shape_:
        if x < 0:
            raise ValueError("negative dimensions are not allowed")
        count *= x
    a = frombuffer(bytearray(data[8 + k + n:]), field("descr"), count)
    return a.reshape(shape_[::-1]).T if field("fortran_order") == "True" else a.reshape(shape_)


def save(file, arr, allow_pickle=True):
    if hasattr(file, "write"):
        file.write(_npy(arr))
        return
    file = str(file)
    with open(file if file.endswith(".npy") else file + ".npy", "wb") as f:
        f.write(_npy(arr))


def load(file, mmap_mode=None, allow_pickle=False):
    if hasattr(file, "read"):
        data = file.read()
    else:
        with open(file, "rb") as f:
            data = f.read()
    if data[:2] == b"PK":
        raise NotImplementedError(".npz files are not supported by Viper")
    return _read_npy(data)


def set_module(m): return lambda f: f


from numpy import linalg, random, exceptions
from numpy.lib import stride_tricks
