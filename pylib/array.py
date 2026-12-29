"""Arrays of numbers. The items are in a bytearray that memoryviews share; what works on them is in runtime/ext_array.cpp."""
import operator as _operator
import sys as _sys
import _array

typecodes = "bBuwhHiIlLqQfd"
_ORDER = "le" if _sys.byteorder == "little" else "be"
_new_object = object.__new__


def _kind(code, itemsize):
    """The machine format code of a type code, as pickles name it."""
    if code in "uw":
        return (18 if itemsize == 2 else 20) + (_ORDER == "be")
    if code in "fd":
        return (14 if code == "f" else 16) + (_ORDER == "be")
    n = "bBhHiIqQ".index(code if code not in "lL" else {4: "i", 8: "q"}[itemsize] if code == "l" else {4: "I", 8: "Q"}[itemsize])
    return {0: 1, 1: 0}[n] if n < 2 else 2 + 4 * ((n - 2) // 2) + (_ORDER == "be") + (0 if n % 2 else 2)


class array:
    __slots__ = ("_b", "_code", "__weakref__")
    __hash__ = None

    def __new__(cls, *args, **kwargs):
        if kwargs and (cls is array or cls.__init__ is object.__init__):
            raise TypeError("array.array() takes no keyword arguments")
        if not args:
            raise TypeError("array() takes at least 1 argument (0 given)")
        if len(args) > 2:
            raise TypeError(f"array() takes at most 2 arguments ({len(args)} given)")
        code = args[0]
        if not isinstance(code, str):
            raise TypeError("array() argument 1 must be a unicode character, not " + type(code).__name__)
        if len(code) != 1:
            raise TypeError(f"array() argument 1 must be a unicode character, not a string of length {len(code)}")
        if code == "u":
            import warnings
            warnings.warn("The 'u' type code is deprecated and will be removed in Python 3.16", DeprecationWarning, stacklevel=2)
        init = args[1] if len(args) == 2 else None
        if code not in "uw":
            if isinstance(init, str):
                raise TypeError(f"cannot use a str to initialize an array with typecode '{code}'")
            if isinstance(init, array) and init._code in "uw":
                raise TypeError(f"cannot use a unicode array to initialize an array with typecode '{code}'")
        if code not in typecodes:
            raise ValueError("bad typecode (must be b, B, u, h, H, i, I, l, L, q, Q, f or d)")
        self = _new_object(cls)
        self._code, self._b = code, bytearray()
        if isinstance(init, (bytes, bytearray)):
            self.frombytes(init)
        elif isinstance(init, array) and init._code == code:
            self._b = bytearray(init._b)
        elif len(args) == 2:
            if isinstance(init, str):
                self.fromunicode(init)
            else:
                for v in init:
                    self.append(v)
        return self

    def _new(self, data):
        r = _new_object(array)
        r._code, r._b = self._code, data
        return r

    def _same(self, o, what):
        if not isinstance(o, array):
            raise TypeError(f'can only {what} array (not "{type(o).__name__}") to array')
        if o._code != self._code:
            raise TypeError("bad argument type for built-in operation")
        return o._b

    @property
    def typecode(self): return self._code

    @property
    def itemsize(self): return _array.size(self._code)

    __len__, __iter__, __contains__, __buffer__ = _array.__len__, _array.__iter__, _array.__contains__, _array.__buffer__
    __getitem__, __setitem__ = _array.__getitem__, _array.__setitem__
    append, insert, pop, remove, index, count = _array.append, _array.insert, _array.pop, _array.remove, _array.index, _array.count
    tolist, tobytes, reverse, byteswap, clear, _resizing = _array.tolist, _array.tobytes, _array.reverse, _array.byteswap, _array.clear, _array._resizing

    def __repr__(self):
        name = type(self).__name__
        if not self._b:
            return f"{name}('{self._code}')"
        return f"{name}('{self._code}', {self.tounicode()!r})" if self._code in "uw" else f"{name}('{self._code}', {self.tolist()!r})"

    def _get_slice(self, i):
        n = self.itemsize
        lo, hi, step = i.indices(len(self))
        if step == 1:
            return self._new(self._b[lo * n:max(lo, hi) * n])
        b = self._b
        return self._new(bytearray().join([b[k * n:k * n + n] for k in range(lo, hi, step)]))

    def _set_slice(self, i, v):
        i.indices(len(self))
        if not isinstance(v, array):
            raise TypeError(f'can only assign array (not "{type(v).__name__}") to array slice')
        if v._code != self._code:
            raise TypeError("bad argument type for built-in operation")
        n, data = self.itemsize, bytes(v._b)
        lo, hi, step = i.indices(len(self))
        if step == 1:
            hi = max(lo, hi)
            if len(data) != (hi - lo) * n:
                self._resizing()
            self._b[lo * n:hi * n] = data
            return
        places = range(lo, hi, step)
        if len(places) * n != len(data):
            raise ValueError(f"attempt to assign array of size {len(data) // n} to extended slice of size {len(places)}")
        for j, k in enumerate(places):
            self._b[k * n:k * n + n] = data[j * n:j * n + n]

    def __delitem__(self, i):
        n, size = self.itemsize, len(self)
        if isinstance(i, slice):
            places = range(*i.indices(size))
            if not places:
                return
            self._resizing()
            if places.step in (1, -1):
                lo = min(places[0], places[-1])
                del self._b[lo * n:(lo + len(places)) * n]
            else:
                b, gone = self._b, set(places)
                self._b[:] = b"".join([b[k * n:k * n + n] for k in range(size) if k not in gone])
            return
        if not hasattr(type(i), "__index__"):
            raise TypeError("array indices must be integers")
        i = i.__index__()
        if not -_sys.maxsize <= i <= _sys.maxsize:
            raise IndexError("cannot fit 'int' into an index-sized integer")
        if i < 0:
            i += size
        if not 0 <= i < size:
            raise IndexError("array assignment index out of range")
        self._resizing()
        del self._b[i * n:i * n + n]

    def __add__(self, o): return self._new(self._b + self._same(o, "append"))

    def __iadd__(self, o):
        if not isinstance(o, array):
            raise TypeError(f'can only extend array with array (not "{type(o).__name__}")')
        self.extend(o)
        return self

    def __mul__(self, n): return self._new(self._b * _operator.index(n))
    __rmul__ = __mul__

    def __imul__(self, n):
        n = _operator.index(n)
        if n != 1 and self._b:
            self._resizing()
            self._b *= n
        return self

    def _compare(self, o, f, whole):
        if not isinstance(o, array):
            return NotImplemented
        if whole is not None and len(self) != len(o):
            return whole
        i = _array.difference(self, o)
        if i < 0:
            return f(len(self), len(o))
        return f(self[i], o[i]) if whole is None else whole

    def __eq__(self, o): return self._compare(o, _operator.eq, False)
    def __ne__(self, o): return self._compare(o, _operator.ne, True)
    def __lt__(self, o): return self._compare(o, _operator.lt, None)
    def __le__(self, o): return self._compare(o, _operator.le, None)
    def __gt__(self, o): return self._compare(o, _operator.gt, None)
    def __ge__(self, o): return self._compare(o, _operator.ge, None)
    def __copy__(self): return self._new(bytearray(self._b))
    def __deepcopy__(self, memo, /): return self._new(bytearray(self._b))

    def __reduce_ex__(self, proto, /):
        state = getattr(self, "__dict__", None) or None
        if proto < 3:
            return type(self), (self._code, self.tolist()), state
        return _array_reconstructor, (type(self), self._code, _kind(self._code, self.itemsize), self.tobytes()), state

    def __sizeof__(self): return 80 + len(self._b)
    def __class_getitem__(cls, item, /): return type(list[int])(cls, item)
    def buffer_info(self): return id(self._b), len(self)

    def extend(self, items, /):
        if isinstance(items, array):
            if items._code != self._code:
                raise TypeError("can only extend with array of same kind")
            if items._b:
                self._resizing()
                self._b += bytes(items._b)
        else:
            for v in items:
                self.append(v)

    def fromlist(self, items, /):
        if not isinstance(items, list):
            raise TypeError("arg must be list")
        if not items:
            return
        self._resizing()
        old, size = len(self._b), len(items)
        try:
            for v in items:
                self.append(v)
                if len(items) != size:
                    raise RuntimeError("list changed size during iteration")
        except BaseException:
            del self._b[old:]
            raise

    def frombytes(self, data, /):
        if isinstance(data, str) or not isinstance(data, (bytes, bytearray, memoryview)) and not hasattr(type(data), "__buffer__"):
            raise TypeError(f"a bytes-like object is required, not '{type(data).__name__}'")
        data = memoryview(data)
        if data.nbytes % self.itemsize:
            raise ValueError("bytes length not a multiple of item size")
        data = data.tobytes()
        if data:
            self._resizing()
            self._b += data

    def tofile(self, f, /):
        for i in range(0, len(self._b), 65536):
            f.write(bytes(self._b[i:i + 65536]))

    def fromfile(self, f, n, /):
        n = _operator.index(n)
        if not -_sys.maxsize <= n <= _sys.maxsize:
            raise OverflowError("Python int too large to convert to C ssize_t")
        if n < 0:
            raise ValueError("negative count")
        data = f.read(n * self.itemsize)
        if not isinstance(data, bytes):
            raise TypeError("read() didn't return bytes")
        self.frombytes(data)
        if len(data) != n * self.itemsize:
            raise EOFError("read() didn't return enough bytes")

    def _encoding(self): return ("utf-16-" if self.itemsize == 2 else "utf-32-") + _ORDER

    def fromunicode(self, s, /):
        if not isinstance(s, str):
            raise TypeError(f"fromunicode() argument must be str, not {"None" if s is None else type(s).__name__}")
        if self._code not in "uw":
            raise ValueError("fromunicode() may only be called on unicode type arrays ('u' or 'w')")
        self.frombytes(s.encode(self._encoding(), "surrogatepass"))

    def tounicode(self):
        if self._code not in "uw":
            raise ValueError("tounicode() may only be called on unicode type arrays ('u' or 'w')")
        return bytes(self._b).decode(self._encoding(), "surrogatepass")


_array.setup(array._get_slice, array._set_slice, iter)


def _array_reconstructor(arraytype, typecode, mformat_code, items, /):
    if not isinstance(arraytype, type):
        raise TypeError(f"first argument must be a type object, not {type(arraytype).__name__}")
    if not issubclass(arraytype, array):
        raise TypeError(f"{arraytype.__name__} is not a subtype of array.array")
    if not isinstance(typecode, str) or len(typecode) != 1:
        raise TypeError("_array_reconstructor() argument 2 must be a unicode character, not " + type(typecode).__name__)
    if typecode not in typecodes:
        raise ValueError("second parameter must be a valid type code")
    if not 0 <= mformat_code <= 21:
        raise ValueError("third argument must be a valid machine format code.")
    if not isinstance(items, bytes):
        raise TypeError(f"fourth argument should be bytes, not {type(items).__name__}")
    r = arraytype.__new__(arraytype, typecode)
    if mformat_code == _kind(typecode, r.itemsize):
        r.frombytes(items)
        return r
    if mformat_code >= 18:
        r.fromunicode(items.decode(("utf-16-" if mformat_code < 20 else "utf-32-") + ("be" if mformat_code % 2 else "le")))
        return r
    import struct
    if mformat_code >= 14:
        code, order = "f" if mformat_code < 16 else "d", mformat_code % 2
    elif mformat_code < 2:
        code, order = "Bb"[mformat_code], 0
    else:
        n = mformat_code - 2
        code, order = "HhIiQq"[n // 4 * 2 + n % 4 // 2], n % 2
    size = struct.calcsize("=" + code)
    if len(items) % size:
        raise ValueError("bytes length not a multiple of item size")
    r.extend(struct.unpack(f"{'>' if order else '<'}{len(items) // size}{code}", items))
    return r


ArrayType = array
if "_collections_abc" in _sys.modules:
    _sys.modules["_collections_abc"].MutableSequence.register(array)
