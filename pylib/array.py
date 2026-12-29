"""Arrays of numbers. The items live in a list, checked on the way in, so memory use is that of a list."""
import sys as _sys
from _struct import calcsize as _calcsize, pack as _pack, unpack as _unpack

typecodes = "bBuwhHiIlLqQfd"
_SIZE = {c: _calcsize("@" + c) if c not in "uw" else 4 if c == "w" else 2 if _sys.platform == "win32" else 4 for c in typecodes}
_LONG = 8 * _SIZE["l"]
_NAME = {"b": "signed char", "B": "unsigned byte integer", "h": "signed short integer", "H": "unsigned short",
         "i": "signed integer", "l": "signed integer"}


def _int(v):
    if isinstance(v, int):
        return int(v)
    if not hasattr(type(v), "__index__"):
        raise TypeError(f"'{type(v).__name__}' object cannot be interpreted as an integer")
    return v.__index__()


def _checker(c):
    """A function that checks one item and gives what the array stores."""
    size = _SIZE[c]
    if c in "uw":
        def check(v):
            if not isinstance(v, str) or len(v) != 1:
                raise TypeError("array item must be a unicode character, not " + type(v).__name__ if c == "w" else "array item must be unicode character")
            return v
    elif c == "d":
        def check(v):
            if type(v) is float:
                return v
            if isinstance(v, (int, float)) or hasattr(type(v), "__float__") or hasattr(type(v), "__index__"):
                return float(v)
            raise TypeError("must be real number, not " + type(v).__name__)
    elif c == "f":
        inner = _checker("d")

        def check(v): return _unpack("f", _pack("f", inner(v)))[0]
    else:
        bits = 8 * size
        lo, hi = (0, (1 << bits) - 1) if c.isupper() else (-(1 << bits - 1), (1 << bits - 1) - 1)

        def check(v):
            if type(v) is not int:
                v = _int(v)
            if lo <= v <= hi:
                return v
            if c in "qQ" or c in "IL" and v >= 1 << _LONG or c in "il" and not -1 << _LONG - 1 <= v < 1 << _LONG - 1:
                if v < 0 and c.isupper():
                    raise OverflowError("can't convert negative int to unsigned")
                raise OverflowError("int too big to convert" if c in "qQ" else "Python int too large to convert to C " + ("unsigned long" if c.isupper() else "long"))
            if c in "IL":
                raise OverflowError("can't convert negative value to unsigned int" if v < 0 else "unsigned int is greater than maximum")
            low = {"b": "signed char", "h": "signed short integer"}.get(c, _NAME[c])
            high = {"b": "signed char", "h": "signed short integer"}.get(c, _NAME[c])
            raise OverflowError(f"{low} is less than minimum" if v < lo else f"{high} is greater than maximum")
    return check


_CHECK = {c: _checker(c) for c in typecodes}


class array:
    __hash__ = None

    def __new__(cls, *args):
        self = object.__new__(cls)
        if not args:
            raise TypeError("array() takes at least 1 argument (0 given)")
        if len(args) > 2:
            raise TypeError(f"array() takes at most 2 arguments ({len(args)} given)")
        code = args[0]
        if not isinstance(code, str) or len(code) != 1:
            raise TypeError("array() argument 1 must be a unicode character, not " + type(code).__name__)
        init = args[1] if len(args) == 2 else ()
        if isinstance(init, str) and code not in "uw":
            raise TypeError(f"cannot use a str to initialize an array with typecode '{code}'")
        if isinstance(init, array) and init.typecode in "uw" and code not in "uw":
            raise TypeError(f"cannot use a unicode array to initialize an array with typecode '{code}'")
        if code not in _CHECK:
            raise ValueError("bad typecode (must be b, B, u, h, H, i, I, l, L, q, Q, f or d)")
        self.typecode, self.itemsize, self._check, self._l = code, _SIZE[code], _CHECK[code], []
        if isinstance(init, (bytes, bytearray)):
            self.frombytes(init)
        else:
            self._l = [self._check(v) for v in init]
        return self

    def _new(self, items):
        r = array(self.typecode)
        r._l = items
        return r

    def _same(self, o, what):
        if not isinstance(o, array):
            raise TypeError(f'can only {what} array (not "{type(o).__name__}") to array')
        if o.typecode != self.typecode:
            raise TypeError("bad argument type for built-in operation")
        return o._l

    def __repr__(self):
        if not self._l:
            return f"array('{self.typecode}')"
        return f"array('{self.typecode}', {self.tounicode()!r})" if self.typecode in "uw" else f"array('{self.typecode}', {self._l!r})"

    def __len__(self): return len(self._l)
    def __iter__(self): return iter(self._l)
    def __contains__(self, v): return v in self._l

    def __getitem__(self, i):
        if isinstance(i, slice):
            return self._new(self._l[i])
        if not isinstance(i, int) and not hasattr(type(i), "__index__"):
            raise TypeError("array indices must be integers")
        try:
            return self._l[i]
        except IndexError:
            raise IndexError("array index out of range") from None

    def __setitem__(self, i, v):
        if isinstance(i, slice):
            if not isinstance(v, array):
                raise TypeError(f'can only assign array (not "{type(v).__name__}") to array slice')
            if v.typecode != self.typecode:
                raise TypeError("bad argument type for built-in operation")
            self._l[i] = list(v._l)
            return
        if not -len(self._l) <= i < len(self._l):
            raise IndexError("array assignment index out of range")
        self._l[i] = self._check(v)

    def __delitem__(self, i):
        if not isinstance(i, slice) and not -len(self._l) <= i < len(self._l):
            raise IndexError("array assignment index out of range")
        del self._l[i]

    def __add__(self, o): return self._new(self._l + self._same(o, "append"))

    def __iadd__(self, o):
        if not isinstance(o, array):
            raise TypeError(f'can only extend with array (not "{type(o).__name__}")')
        self.extend(o)
        return self

    def __mul__(self, n): return self._new(self._l * n) if isinstance(n, int) else NotImplemented
    __rmul__ = __mul__

    def __imul__(self, n):
        self._l *= n
        return self

    def __eq__(self, o): return self._l == o._l if isinstance(o, array) else NotImplemented
    def __lt__(self, o): return self._l < o._l if isinstance(o, array) else NotImplemented
    def __le__(self, o): return self._l <= o._l if isinstance(o, array) else NotImplemented
    def __gt__(self, o): return self._l > o._l if isinstance(o, array) else NotImplemented
    def __ge__(self, o): return self._l >= o._l if isinstance(o, array) else NotImplemented
    def __copy__(self): return self._new(list(self._l))
    def __deepcopy__(self, memo): return self._new(list(self._l))
    def __reduce_ex__(self, proto): return type(self), (self.typecode, list(self._l)), None
    def __buffer__(self, flags=0): return memoryview(self.tobytes())
    def __bytes__(self): return self.tobytes()
    def __class_getitem__(cls, item): return type(list[int])(cls, item)

    def append(self, v): self._l.append(self._check(v))
    def insert(self, i, v): self._l.insert(i, self._check(v))
    def count(self, v): return self._l.count(v)
    def reverse(self): self._l.reverse()
    def tolist(self): return list(self._l)
    def buffer_info(self): return id(self._l), len(self._l)

    def extend(self, items):
        if isinstance(items, array):
            if items.typecode != self.typecode:
                raise TypeError("can only extend with array of same kind")
            self._l += list(items._l)
        else:
            for v in items:
                self._l.append(self._check(v))

    def fromlist(self, items):
        if not isinstance(items, list):
            raise TypeError("arg must be list")
        self._l += [self._check(v) for v in items]

    def pop(self, i=-1):
        if not self._l:
            raise IndexError("pop from empty array")
        if not -len(self._l) <= i < len(self._l):
            raise IndexError("pop index out of range")
        return self._l.pop(i)

    def index(self, v, start=0, stop=_sys.maxsize):
        try:
            return self._l.index(v, start, stop)
        except ValueError:
            raise ValueError("array.index(x): x not in array") from None

    def remove(self, v):
        if v not in self._l:
            raise ValueError("array.remove(x): x not in array")
        self._l.remove(v)

    def clear(self): self._l.clear()

    def _encoding(self): return ("utf-16-" if self.itemsize == 2 else "utf-32-") + ("le" if _sys.byteorder == "little" else "be")

    def tobytes(self):
        if self.typecode in "uw":
            return "".join(self._l).encode(self._encoding(), "surrogatepass")
        return _pack(f"{len(self._l)}{self.typecode}", *self._l)

    def frombytes(self, data):
        data = bytes(data)
        if len(data) % self.itemsize:
            raise ValueError("bytes length not a multiple of item size")
        if self.typecode in "uw":
            self._l += list(data.decode(self._encoding(), "surrogatepass"))
        else:
            self._l += list(_unpack(f"{len(data) // self.itemsize}{self.typecode}", data))

    def byteswap(self):
        data, n = self.tobytes(), self.itemsize
        self._l = []
        self.frombytes(b"".join([data[i:i + n][::-1] for i in range(0, len(data), n)]))

    def tofile(self, f): f.write(self.tobytes())

    def fromfile(self, f, n):
        if n < 0:
            raise ValueError("negative count")
        data = f.read(n * self.itemsize)
        short = len(data) < n * self.itemsize
        self.frombytes(data[:len(data) - len(data) % self.itemsize] if short else data)
        if short:
            raise EOFError("read() didn't return enough bytes")

    def fromunicode(self, s):
        if self.typecode not in "uw":
            raise ValueError("fromunicode() may only be called on unicode type arrays ('u' or 'w')")
        self._l += list(s)

    def tounicode(self):
        if self.typecode not in "uw":
            raise ValueError("tounicode() may only be called on unicode type arrays ('u' or 'w')")
        return "".join(self._l)


ArrayType = array
