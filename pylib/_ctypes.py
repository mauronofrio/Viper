"""The C half of ctypes. Memory, calls and callbacks are in runtime/ext_ctypes.cpp.

Every object has `_vb_` (the bytearray that owns the memory, None if the memory is foreign), `_vo_` (offset in it, or
the address), `_vr_` (the object that owns the memory: itself, or the one it is a part of) and, in that object,
`_vk_`: what the pointers stored in the memory need alive, by offset."""
import operator
import sys

import _ctypes_rt as _rt

__version__ = "1.1.0"
_win = sys.platform == "win32"
RTLD_LOCAL, RTLD_GLOBAL = 0, 0 if _win else 256
FUNCFLAG_STDCALL, FUNCFLAG_CDECL, FUNCFLAG_HRESULT, FUNCFLAG_PYTHONAPI, FUNCFLAG_USE_ERRNO, FUNCFLAG_USE_LASTERROR = 0, 1, 2, 4, 8, 16
SIZEOF_TIME_T = 8
_memmove_addr, _memset_addr = _rt.memmove, _rt.memset
_exe_handle = _rt.exe if _win else None
_pointer_type_cache = {}
_array_cache = {}
_new = object.__new__


CTYPES_MAX_ARGCOUNT = 1024


class ArgumentError(Exception): pass


class _Info:
    """What a type knows about itself: kind is s(imple) S(truct) U(nion) A(rray) P(ointer) F(unction)."""
    def __init__(self, kind, size, align, code=None, swap=False):
        self.kind, self.size, self.align, self.code, self.swap = kind, size, align, code, swap
        self.plain = False          # a simple type itself, not a class derived from it: read as a Python value
        self.final = False
        self.fields = []
        self.pointers = kind in "PF" or (code is not None and code in "zZPOX")


def _info(t):
    i = getattr(t, "_vi_", None) if isinstance(t, type) else None
    return i if isinstance(i, _Info) else None


def _make(cls, owner, offset, root=None):
    self = _new(cls)
    self._vb_, self._vo_, self._vk_ = owner, offset, None
    self._vr_ = self if root is None else root
    return self


def _keep(obj, offset, what):
    root = obj._vr_
    if what is not None:
        if root._vk_ is None:
            root._vk_ = {}
        root._vk_[offset] = what
    elif root._vk_:
        root._vk_.pop(offset, None)


def _need(cls):
    i = _info(cls)
    if i is None:
        raise TypeError("abstract class")
    return i


class CType_Type(type):
    def __mul__(cls, n): return _array(cls, n)
    def __rmul__(cls, n): return _array(cls, n)

    def from_address(cls, address):
        if not isinstance(address, int):
            raise TypeError("integer expected")
        _need(cls)
        return _make(cls, None, address)

    def from_buffer(cls, source, offset=0):
        n = _need(cls).size
        keep = None
        if isinstance(source, _CData):
            owner, at, size = source._vb_, source._vo_, sizeof(source)
            keep = source._vr_
        elif type(source).__name__ == "mmap" and hasattr(source, "_address"):
            owner, at, size = None, source._address(), len(source)
            keep = source
        else:
            v = _rt.view(source)
            if v is None:
                f = getattr(type(source), "__buffer__", None)
                v = _rt.view(memoryview(source)) if f or isinstance(source, (bytes, memoryview)) else None
                if v is None:
                    memoryview(source)
                    raise TypeError("underlying buffer is not writable")
            owner, at, size = v
        _room(n, size, offset)
        obj = _make(cls, owner, at + offset)
        obj._vk_ = {-1: source if keep is None else keep}
        return obj

    def from_buffer_copy(cls, source, offset=0):
        n = _need(cls).size
        data = bytes(memoryview(source))
        _room(n, len(data), offset)
        return _make(cls, bytearray(data[offset:offset + n]), 0)

    def in_dll(cls, dll, name):
        _need(cls)
        address = _rt.symbol(dll._handle, name)
        if address is None:
            raise ValueError(f"symbol '{name}' not found")
        obj = _make(cls, None, address)
        obj._vk_ = {-1: dll}
        return obj

    def from_param(cls, value):
        if isinstance(value, cls):
            return value
        if isinstance(value, CArgObject) and isinstance(value._obj, cls):
            return value
        if cls._vi_.kind == "A" and isinstance(value, (bytes, str)) and _info(cls._type_).code == ("c" if isinstance(value, bytes) else "u"):
            if len(value) > cls._length_:
                raise ValueError("Invalid length")
            a = cls()
            a.value = value
            return a
        if hasattr(value, "_as_parameter_"):
            return cls.from_param(value._as_parameter_)
        raise TypeError(f"expected {cls.__name__} instance instead of {type(value).__name__}")


def _room(n, size, offset):
    if offset < 0:
        raise ValueError("offset cannot be negative")
    if n > size - offset:
        raise ValueError(f"Buffer size too small ({size} instead of at least {n + offset} bytes)")


class _CData:
    _b_needsfree_ = 1

    @property
    def _objects(self): return self._vr_._vk_

    @property
    def _b_base_(self): return None if self._vr_ is self else self._vr_

    def __buffer__(self, flags):
        n = sizeof(self)
        if self._vb_ is None:
            return memoryview(_rt.read(None, self._vo_, n))
        return memoryview(self._vb_)[self._vo_:self._vo_ + n]

    def __ctypes_from_outparam__(self): return self

    def __reduce__(self):
        if _has_pointers(type(self)):
            raise ValueError("ctypes objects containing pointers cannot be pickled")
        d = {k: v for k, v in self.__dict__.items() if k not in ("_vb_", "_vo_", "_vk_", "_vr_")}
        return _unpickle, (type(self), (d, _rt.read(self._vb_, self._vo_, sizeof(self))))

    __hash__ = object.__hash__


def _unpickle(cls, state):
    obj = _make(cls, bytearray(state[1]), 0)
    obj.__dict__.update(state[0])
    return obj


def _has_pointers(t): return t._vi_.pointers


# ---------- values in memory ----------
def _load(t, owner, offset, root):
    """What reading a field or an element of type t gives."""
    i = t._vi_
    if i.plain:
        if i.code == "O" and root._vk_ is None and owner is not None and _rt.get(owner, offset, "P") is None:
            raise ValueError("PyObject is NULL")
        return _rt.get(owner, offset, i.code, i.swap)
    if i.kind == "A" and i.code == "c":
        return _rt.text(owner, offset, t._length_, False)
    if i.kind == "A" and i.code == "u":
        return _rt.text(owner, offset, t._length_, True)
    return _make(t, owner, offset, root)


def _store(t, obj, offset, value):
    """Assignment to the memory of `obj` (at `offset`, counted like its own) of a value for type t."""
    i, owner = t._vi_, obj._vb_
    if i.kind == "s" and not isinstance(value, _CData):
        k = _rt.put(owner, offset, i.code, value, i.swap)
        if i.pointers:
            _keep(obj, offset, k)
        return
    if i.kind == "A" and i.code == "c" and not isinstance(value, _CData):
        if not isinstance(value, bytes):
            raise TypeError(f"expected bytes, {type(value).__name__} found")
        if len(value) > t._length_:
            raise ValueError(f"bytes too long ({len(value)}, maximum length {t._length_})")
        _rt.write(owner, offset, value + b"\0" if len(value) < t._length_ else value)
        return
    if i.kind == "A" and i.code == "u" and not isinstance(value, _CData):
        if not isinstance(value, str):
            raise TypeError(f"unicode string expected instead of {type(value).__name__} instance")
        w = _rt.wide(value)
        n = len(w) // _WCHAR - 1
        if n > t._length_:
            raise ValueError(f"string too long ({n}, maximum length {t._length_})")
        _rt.write(owner, offset, w if n < t._length_ else w[:-_WCHAR])
        return
    if isinstance(value, t):
        _rt.write(owner, offset, _rt.read(value._vb_, value._vo_, i.size))
        if i.pointers:
            _keep(obj, offset, value._vr_)
        return
    if i.kind == "P":
        if value is None:
            _rt.put(owner, offset, "P", 0)
            _keep(obj, offset, None)
            return
        if isinstance(value, Array) and issubclass(type(value)._type_, t._type_):
            _rt.put(owner, offset, "P", addressof(value))
            _keep(obj, offset, value)
            return
    if i.kind == "s":                                # another ctypes object where a value is wanted
        _rt.put(owner, offset, i.code, value, i.swap)
        return
    if isinstance(value, tuple):
        try:
            new = t(*value)
        except Exception as e:
            raise RuntimeError(f"({t.__name__}) {type(e).__name__}: {e}")
        return _store(t, obj, offset, new)
    if i.kind == "F" and value is None:
        _rt.put(owner, offset, "P", 0)
        return
    raise TypeError(f"incompatible types, {type(value).__name__} instance instead of {t.__name__} instance")


# ---------- simple types ----------
class PyCSimpleType(CType_Type):
    def __init__(cls, name, bases, ns, **kw):
        super().__init__(name, bases, ns)
        code = getattr(cls, "_type_", None)
        if code is None:
            if bases and _CData not in bases:
                raise AttributeError("class must define a '_type_' attribute")
            return
        if not isinstance(code, str):
            raise TypeError("class must define a '_type_' string attribute")
        if len(code) != 1:
            raise ValueError("class must define a '_type_' attribute which must be a string of length 1")
        size = _rt.size(code)
        if not size:
            raise AttributeError("class must define a '_type_' attribute which must be\na single character string containing one of 'cbBhHiIlLfuzZqQPXOv?g'.")
        i = cls._vi_ = _Info("s", size, size, code, "_swapped_" in ns)
        i.plain = bases[0] is _SimpleCData
        if i.plain and code in "hHiIlLqQfd" and "_swapped_" not in ns:
            other = PyCSimpleType(name, bases, {"_type_": code, "_swapped_": True, "__module__": cls.__module__})
            cls.__ctype_le__ = other.__ctype_le__ = cls
            cls.__ctype_be__ = other.__ctype_be__ = other

    def from_param(cls, value):
        if isinstance(value, cls):
            return value
        code = cls._vi_.code
        if code in "zZP":
            return _pointer_param(cls, code, value)
        if isinstance(value, CArgObject) and value._code == code:
            return value
        try:
            if code == "O":
                return cls(value)
            k = _rt.put(_SCRATCH, 0, code, value)
            return CArgObject(code, _rt.get(_SCRATCH, 0, code), None)
        except (TypeError, ValueError, OverflowError):
            if hasattr(value, "_as_parameter_"):
                return cls.from_param(value._as_parameter_)
            raise


_SCRATCH = bytearray(16)
_ZNAME = {"z": "c_char_p", "Z": "c_wchar_p", "P": "c_void_p"}


def _pointer_param(cls, code, value):
    if value is None:
        return CArgObject("P", None, None)
    if code != "Z" and isinstance(value, bytes):
        return CArgObject("z", value, value)
    if code != "z" and isinstance(value, str):
        return CArgObject("Z", value, value)
    if code == "P":
        if isinstance(value, int):
            return CArgObject("P", value, None)
        if isinstance(value, (Array, _Pointer, CFuncPtr)) or isinstance(value, CArgObject) and value._code == "P":
            return value
        if isinstance(value, _SimpleCData) and value._vi_.code in "zZ":
            return value
    else:
        want = "c" if code == "z" else "u"
        t = value._obj if isinstance(value, CArgObject) else value
        if isinstance(value, (Array, _Pointer)):
            i = _info(type(value)._type_)
            if i and i.code == want and i.kind == "s":
                return value
        if isinstance(value, CArgObject) and isinstance(t, _SimpleCData) and t._vi_.code == want:
            return value
    if hasattr(value, "_as_parameter_"):
        return cls.from_param(value._as_parameter_)
    raise TypeError(f"'{type(value).__name__}' object cannot be interpreted as ctypes.{_ZNAME[code]}")


class _SimpleCData(_CData, metaclass=PyCSimpleType):
    def __new__(cls, *args, **kw):
        i = _need(cls)
        return _make(cls, bytearray(i.size), 0)

    def __init__(self, value=None):
        if value is not None:
            self.value = value

    @property
    def value(self):
        i = self._vi_
        if i.code == "O" and self._vb_ is not None and _rt.get(self._vb_, self._vo_, "P") is None:
            raise ValueError("PyObject is NULL")
        return _rt.get(self._vb_, self._vo_, i.code, i.swap)

    @value.setter
    def value(self, v):
        i = self._vi_
        k = _rt.put(self._vb_, self._vo_, i.code, v, i.swap)
        if i.pointers:
            _keep(self, self._vo_, k)

    def __bool__(self):
        return any(_rt.read(self._vb_, self._vo_, self._vi_.size))

    def __repr__(self):
        if type(self).__bases__[0] is not _SimpleCData:
            return object.__repr__(self)
        return f"{type(self).__name__}({self.value!r})"

    def __ctypes_from_outparam__(self):
        return self.value if self._vi_.plain else self


_WCHAR = _rt.size("u")


# ---------- structures and unions ----------
class CField:
    def __init__(self, name, type, offset, size, bits, shift, index):
        self.name, self._t, self.offset, self._size, self._bits, self._shift = name, type, offset, size, bits, shift
        self.size = size if bits is None else (bits << 16) + shift
        i = type._vi_
        self._quick = i.plain and bits is None and not i.pointers
        self._code, self._swap, self._signed = i.code, i.swap, i.code in tuple("bhilq")

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        if self._quick:
            return _rt.get(obj._vb_, obj._vo_ + self.offset, self._code, self._swap)
        if self._bits is not None:
            v = _rt.bits(obj._vb_, obj._vo_ + self.offset, self._size, self._shift, self._bits, self._signed, self._swap)
            return bool(v) if self._code == "?" else v
        return _load(self._t, obj._vb_, obj._vo_ + self.offset, obj._vr_)

    def __set__(self, obj, value):
        if self._bits is not None:
            _rt.set_bits(obj._vb_, obj._vo_ + self.offset, self._size, self._shift, self._bits, operator.index(value), self._swap)
        elif self._quick and not isinstance(value, _CData):
            _rt.put(obj._vb_, obj._vo_ + self.offset, self._code, value, self._swap)
        else:
            _store(self._t, obj, obj._vo_ + self.offset, value)

    def __repr__(self):
        if self._bits is not None:
            return f"<Field type={self._t.__name__}, ofs={self.offset}:{self._shift}, bits={self._bits}>"
        return f"<Field type={self._t.__name__}, ofs={self.offset}, size={self.size}>"


class _Anonymous:
    """A field of an anonymous member, seen from the outside."""
    def __init__(self, outer, inner): self._outer, self._inner, self.offset, self.size = outer, inner, outer.offset + inner.offset, inner.size

    def __get__(self, obj, owner=None):
        return self if obj is None else self._inner.__get__(self._outer.__get__(obj))

    def __set__(self, obj, value): self._inner.__set__(self._outer.__get__(obj), value)
    def __repr__(self): return repr(self._inner).replace(f"ofs={self._inner.offset}", f"ofs={self.offset}", 1)


class _Aggregate(CType_Type):
    _union = False

    def __init__(cls, name, bases, ns, **kw):
        super().__init__(name, bases, ns)
        if bases and _CData in bases:
            return
        old = _info(bases[0]) if bases else None
        i = _Info("U" if cls._union else "S", 0, 1)
        if old:
            old.final = True
            i.size, i.align, i.fields, i.pointers = old.size, old.align, list(old.fields), old.pointers
        type.__setattr__(cls, "_vi_", i)
        if "_fields_" in ns:
            cls._fields_ = ns["_fields_"]

    def __setattr__(cls, name, value):
        super().__setattr__(name, value)
        if name == "_fields_":
            _layout(cls, value, cls._union)


class PyCStructType(_Aggregate): pass
class UnionType(_Aggregate): _union = True


def _layout(cls, fields, union):
    info = cls.__dict__.get("_vi_")
    if info is None:
        return
    if info.final:
        raise AttributeError("_fields_ is final")
    pack, least, big = getattr(cls, "_pack_", None), getattr(cls, "_align_", 1), hasattr(cls, "_swappedbytes_")
    if pack is not None and (not isinstance(pack, int) or pack < 0):
        raise ValueError("_pack_ must be a non-negative integer")
    if not isinstance(least, int) or least < 0 or least & (least - 1):
        raise ValueError("_align_ must be a non-negative integer" if not isinstance(least, int) or least < 0 else "_align_ must be a power of two")
    if not isinstance(fields, (list, tuple)):
        raise TypeError("_fields_ must be a sequence of pairs")
    size, align, largest = info.size, max(info.align, least), info.size
    offset, unit, used = (0 if union else size), 0, 0
    for n, f in enumerate(fields):
        if not isinstance(f, tuple) or len(f) not in (2, 3) or not isinstance(f[0], str):
            raise TypeError("_fields_ must be a sequence of (name, C type) pairs")
        name, t = f[0], f[1]
        i = _info(t)
        if i is None:
            raise TypeError(f"second item in _fields_ tuple (index {n}) must be a C type")
        i.final = True
        bits = None
        if len(f) == 3:
            bits = f[2]
            if i.kind != "s" or i.code not in "bBhHiIlLqQ?cu":
                raise TypeError(f"bit fields not allowed for type {t.__name__}")
            if not isinstance(bits, int) or bits <= 0 or bits > i.size * 8:
                raise ValueError(f"number of bits invalid for bit field '{name}'" if sys.version_info >= (3, 14) else "number of bits invalid for bit field")
        a = min(pack, i.align) if pack else i.align
        if union:
            offset = unit = used = 0
        shift = 0
        if bits is not None and unit and used + bits <= unit and (i.size * 8 == unit if _win else i.size * 8 <= unit):
            place, shift = offset - i.size, used
            used += bits
        elif bits is not None and unit and not _win and i.size * 8 >= unit and used + bits <= i.size * 8:
            offset += i.size - unit // 8
            unit = i.size * 8
            place, shift = offset - i.size, used
            used += bits
        else:
            if offset % a:
                offset += a - offset % a
            place = offset
            offset += i.size
            unit, used = (i.size * 8, bits) if bits is not None else (0, 0)
            align = max(align, a)
        if bits is not None and big:
            shift = unit - shift - bits
        field = CField(name, t, place, i.size, bits, shift, n)
        type.__setattr__(cls, name, field)
        info.fields.append(name)
        info.pointers = info.pointers or i.pointers
        largest = max(largest, offset)
    size = largest
    if size % align:
        size += align - size % align
    info.size, info.align, info.final = size, align, True
    for name in getattr(cls, "_anonymous_", ()):
        outer = cls.__dict__.get(name)
        if outer is None:
            raise AttributeError(name)
        if not isinstance(outer, CField):
            raise AttributeError(f"'{name}' is specified in _anonymous_ but not in _fields_")
        for inner in outer._t._vi_.fields:
            type.__setattr__(cls, inner, _Anonymous(outer, getattr(outer._t, inner)))
        for inner in getattr(outer._t, "_anonymous_", ()):
            for deep in getattr(outer._t, inner)._t._vi_.fields:
                type.__setattr__(cls, deep, _Anonymous(outer, getattr(outer._t, deep)))


def _record_new(cls, *args, **kw):
    i = _need(cls)
    i.final = True
    return _make(cls, bytearray(i.size), 0)


def _record_init(self, *args, **kw):
    names = self._vi_.fields
    for n, v in enumerate(args):
        if n == len(names):
            raise TypeError("too many initializers")
        if names[n] in kw:
            raise TypeError(f"duplicate values for field {names[n]!r}")
        setattr(self, names[n], v)
    for k, v in kw.items():
        setattr(self, k, v)


class Structure(_CData, metaclass=PyCStructType):
    __new__, __init__ = _record_new, _record_init


class Union(_CData, metaclass=UnionType):
    __new__, __init__ = _record_new, _record_init


# ---------- arrays ----------
def _home(t):
    """The module a derived type belongs to: CPython takes that of the caller."""
    m = t.__module__
    return "__main__" if m in ("ctypes", "_ctypes") else m


class PyCArrayType(CType_Type):
    def __init__(cls, name, bases, ns, **kw):
        super().__init__(name, bases, ns)
        if bases and _CData in bases:
            return
        n, t = getattr(cls, "_length_", None), getattr(cls, "_type_", None)
        if n is None:
            raise AttributeError("class must define a '_length_' attribute")
        if not isinstance(n, int):
            raise TypeError("The '_length_' attribute must be an integer")
        if n < 0:
            raise ValueError("The '_length_' attribute must not be negative")
        if t is None:
            raise AttributeError("class must define a '_type_' attribute")
        i = _info(t)
        if i is None:
            raise TypeError("_type_ must have storage info")
        i.final = True
        new = cls._vi_ = _Info("A", i.size * n, i.align, i.code if i.plain and i.code in "cu" else None)
        new.pointers = i.pointers


def _array(t, n):
    if not isinstance(n, int):
        raise TypeError(f"can't multiply sequence by non-int of type '{type(n).__name__}'")
    if n < 0:
        raise ValueError(f"Array length must be >= 0, not {n}")
    a = _array_cache.get((t, n))
    if a is None:
        if _info(t) is None:
            raise TypeError("_type_ must have storage info")
        a = _array_cache[t, n] = PyCArrayType(f"{t.__name__}_Array_{n}", (Array,), {"_length_": n, "_type_": t, "__module__": _home(t)})
    return a


class Array(_CData, metaclass=PyCArrayType):
    def __new__(cls, *args, **kw):
        return _make(cls, bytearray(_need(cls).size), 0)

    def __init__(self, *args):
        for n, v in enumerate(args):
            self[n] = v

    def __len__(self): return type(self)._length_

    def __getitem__(self, k):
        cls = type(self)
        n, t = cls._length_, cls._type_
        i = t._vi_
        if isinstance(k, slice):
            a, b, s = k.indices(n)
            at = range(a, b, s)
            if i.plain and not i.swap:
                r = _rt.many(self._vb_, self._vo_ + a * i.size, i.code, len(at), s) if at else []
                return b"".join(r) if i.code == "c" else "".join(r) if i.code == "u" else r
            return [self[x] for x in at]
        if not hasattr(k, "__index__"):
            raise TypeError("indices must be integers")
        k = operator.index(k)
        if k < 0:
            k += n
        if not 0 <= k < n:
            raise IndexError("invalid index")
        if i.plain:
            return _rt.get(self._vb_, self._vo_ + k * i.size, i.code, i.swap)
        return _load(t, self._vb_, self._vo_ + k * i.size, self._vr_)

    def __setitem__(self, k, value):
        cls = type(self)
        n, t = cls._length_, cls._type_
        if isinstance(k, slice):
            at = range(*k.indices(n))
            if len(at) != len(value):
                raise ValueError("Can only assign sequence of same size")
            for x, v in zip(at, value):
                self[x] = v
            return
        if not hasattr(k, "__index__"):
            raise TypeError("indices must be integer")
        k = operator.index(k)
        if k < 0:
            k += n
        if not 0 <= k < n:
            raise IndexError("invalid index")
        _store(t, self, self._vo_ + k * t._vi_.size, value)

    def __delitem__(self, k): raise TypeError("Array does not support item deletion")

    def _code(self, name):
        c = self._vi_.code
        if c is None or name == "raw" and c != "c":
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        return c

    @property
    def value(self): return _rt.text(self._vb_, self._vo_, type(self)._length_, self._code("value") == "u")

    @value.setter
    def value(self, v):
        n = type(self)._length_
        if self._code("value") == "c":
            if not isinstance(v, bytes):
                raise TypeError(f"bytes expected instead of {type(v).__name__} instance")
            if len(v) > n:
                raise ValueError("byte string too long")
            _rt.write(self._vb_, self._vo_, v + b"\0" if len(v) < n else v)
            return
        if not isinstance(v, str):
            raise TypeError(f"unicode string expected instead of {type(v).__name__} instance")
        w = _rt.wide(v)
        if len(w) // _WCHAR - 1 > n:
            raise ValueError("string too long")
        _rt.write(self._vb_, self._vo_, w if len(w) // _WCHAR <= n else w[:-_WCHAR])

    @property
    def raw(self):
        self._code("raw")
        return _rt.read(self._vb_, self._vo_, type(self)._length_)

    @raw.setter
    def raw(self, v):
        self._code("raw")
        v = bytes(memoryview(v))
        if len(v) > type(self)._length_:
            raise ValueError("byte string too long")
        _rt.write(self._vb_, self._vo_, v)


# ---------- pointers ----------
class PyCPointerType(CType_Type):
    def __init__(cls, name, bases, ns, **kw):
        super().__init__(name, bases, ns)
        if bases and _CData in bases:
            return
        cls._vi_ = _Info("P", 8, 8)
        t = getattr(cls, "_type_", None)
        if t is not None:
            cls.set_type(t)

    def set_type(cls, t):
        if _info(t) is None:
            raise TypeError("_type_ must have storage info")
        cls._type_ = t

    def from_param(cls, value):
        if value is None:
            return value
        t = getattr(cls, "_type_", None)
        if t is None:
            raise TypeError("abstract class")
        if isinstance(value, t):
            return byref(value)
        if isinstance(value, CArgObject) and isinstance(value._obj, t):
            return value
        if isinstance(value, (Array, _Pointer)):
            u = getattr(type(value), "_type_", None)
            if u is not None and issubclass(u, t):
                return value
        return CType_Type.from_param(cls, value)


class _Pointer(_CData, metaclass=PyCPointerType):
    def __new__(cls, *args):
        if getattr(cls, "_type_", None) is None:
            raise TypeError("Cannot create instance: has no _type_")
        return _make(cls, bytearray(8), 0)

    def __init__(self, target=None):
        if target is not None:
            self.contents = target

    def _target(self):
        p = _rt.get(self._vb_, self._vo_, "P")
        if p is None:
            raise ValueError("NULL pointer access")
        return p

    @property
    def contents(self):
        return _make(type(self)._type_, None, self._target(), self._vr_)

    @contents.setter
    def contents(self, obj):
        t = type(self)._type_
        if not isinstance(obj, t):
            raise TypeError(f"expected {t.__name__} instead of {type(obj).__name__} instance")
        _rt.put(self._vb_, self._vo_, "P", addressof(obj))
        _keep(self, self._vo_, obj)

    def __bool__(self): return _rt.get(self._vb_, self._vo_, "P") is not None

    def __getitem__(self, k):
        t = type(self)._type_
        i = t._vi_
        if isinstance(k, slice):
            step = 1 if k.step is None else operator.index(k.step)
            if step == 0:
                raise ValueError("slice step cannot be zero")
            if k.start is None and step < 0:
                raise ValueError("slice start is required for step < 0")
            if k.stop is None:
                raise ValueError("slice stop is required")
            a = 0 if k.start is None else operator.index(k.start)
            at = range(a, operator.index(k.stop), step)
            if i.plain and not i.swap:
                r = _rt.many(None, self._target() + a * i.size, i.code, len(at), step) if at else []
                return b"".join(r) if i.code == "c" else "".join(r) if i.code == "u" else r
            return [self[x] for x in at]
        if not hasattr(k, "__index__"):
            raise TypeError("Pointer indices must be integer")
        return _load(t, None, self._target() + operator.index(k) * i.size, self._vr_)

    def __setitem__(self, k, value):
        t = type(self)._type_
        if not hasattr(k, "__index__"):
            raise TypeError("Pointer indices must be integer")
        p = self._target() + operator.index(k) * t._vi_.size
        _store(t, _make(t, None, p, self._vr_), p, value)

    def __iter__(self): raise TypeError(f"'{type(self).__name__}' object is not iterable")


def POINTER(t):
    p = _pointer_type_cache.get(t)
    if p is not None:
        return p
    if isinstance(t, str):
        p = PyCPointerType("LP_" + t, (_Pointer,), {"__module__": "__main__"})
        _pointer_type_cache[id(p)] = p
        return p
    if not isinstance(t, type):
        raise TypeError("must have a ctypes type")
    p = _pointer_type_cache[t] = PyCPointerType("LP_" + t.__name__, (_Pointer,), {"_type_": t, "__module__": _home(t)})
    return p


def pointer(obj): return POINTER(type(obj))(obj)


# ---------- functions ----------
class CArgObject:
    """An argument ready for a call: byref(), or what from_param() made of a Python value."""
    def __init__(self, code, value, obj): self._code, self._value, self._obj = code, value, obj

    def __repr__(self):
        c = {"P": "P", "z": "z", "Z": "Z"}.get(self._code, self._code)
        return f"<cparam '{c}' ({self._value})>" if self._code not in "PzZ" else f"<cparam '{c}' ({id(self._obj) if self._value is None else self._value!r})>"


def byref(obj, offset=0):
    if not isinstance(obj, _CData):
        raise TypeError(f"byref() argument must be a ctypes instance, not '{type(obj).__name__}'")
    return CArgObject("P", addressof(obj) + offset, obj)


class _Refuse(Exception): pass


def _argument(v, n):
    """The code and the plain value of argument n."""
    if v is None:
        return "P", None
    if isinstance(v, CArgObject):
        return v._code, v._value
    if isinstance(v, _CData):
        i = v._vi_
        if i.kind == "s":
            if i.code in "zZPO":
                return "P", _rt.get(v._vb_, v._vo_, "P")
            return i.code, _rt.get(v._vb_, v._vo_, i.code, i.swap)
        if i.kind == "A":
            return "P", addressof(v)
        if i.kind in "PF":
            return "P", _rt.get(v._vb_, v._vo_, "P")
        return "V", _rt.read(v._vb_, v._vo_, i.size)
    if isinstance(v, int):
        if not -2 ** 31 <= v < 2 ** 32:
            raise OverflowError("int too long to convert")
        return "i", v
    if isinstance(v, bytes):
        return "z", v
    if isinstance(v, str):
        return "Z", v
    if hasattr(v, "_as_parameter_"):
        return _argument(v._as_parameter_, n)
    raise TypeError(f"Don't know how to convert parameter {n}")


class PyCFuncPtrType(CType_Type):
    def __init__(cls, name, bases, ns, **kw):
        super().__init__(name, bases, ns)
        if bases and _CData in bases:
            return
        cls._vi_ = _Info("F", 8, 8)
        flags = getattr(cls, "_flags_", None)
        if not isinstance(flags, int):
            raise TypeError("class must define _flags_ which must be an integer")
        a = getattr(cls, "_argtypes_", None)
        cls._vsig_ = _signature(getattr(cls, "_restype_", None), None if a is None else _checked(a))


def _checked(types):
    if not isinstance(types, (tuple, list)):
        raise TypeError("_argtypes_ must be a sequence of types")
    for n, t in enumerate(types):
        if not hasattr(t, "from_param"):
            raise TypeError(f"item {n + 1} in _argtypes_ has no from_param method")
    return tuple(types)


def _signature(restype, argtypes):
    """(argtypes, their codes if all are plain, restype, code and size of the result, result type to build, function to call on it)"""
    codes = None
    if argtypes is not None:
        codes = ""
        for t in argtypes:
            i = _info(t)
            if i is None or not i.plain or i.swap or i.code == "O" or "from_param" in t.__dict__:
                codes = None
                break
            codes += i.code
    if restype is None:
        return argtypes, codes, None, "", 0, None, None
    i = _info(restype)
    if i is None:
        if not callable(restype):
            raise TypeError("restype must be a type, a callable, or None")
        return argtypes, codes, restype, "i", 4, None, restype
    check = getattr(restype, "_check_retval_", None)
    if i.plain:
        return argtypes, codes, restype, i.code, i.size, None, check
    if i.kind == "A":
        raise TypeError("ctypes: a function cannot return an array")
    return argtypes, codes, restype, "V" if i.kind in "SU" else "P", i.size, restype, check


def _report(stage, f, e):
    sys.stdout.flush()
    print(f"Exception ignored on {stage} {f!r}:\n{type(e).__name__}: {e}", file=sys.stderr)


def _received(t, data):
    """An argument of a callback that is not a plain value."""
    obj = _make(t, bytearray(data), 0)
    return _rt.get(obj._vb_, 0, "O") if t._vi_.code == "O" and t._vi_.plain else obj


class CFuncPtr(_CData, metaclass=PyCFuncPtrType):
    def __new__(cls, *args, **kw):
        if not hasattr(cls, "_vsig_"):
            raise TypeError("cannot construct instance of this class: no argtypes")
        self = _make(cls, bytearray(8), 0)
        self._vs_, self._vp_, self._vc_, self._ve_ = None, None, None, None      # own signature, paramflags, COM index, errcheck
        return self

    def __init__(self, *args):
        if not args:
            return
        a = args[0]
        if isinstance(a, tuple):
            if len(a) != 2:
                raise TypeError(f"argument 1 must be sequence of length 2, not {len(a)}")
            name, dll = a
            handle = getattr(dll, "_handle", None)
            if not isinstance(handle, int):
                raise TypeError("the _handle attribute of the second argument must be an integer")
            address = _rt.symbol(handle, name)
            if address is None:
                raise AttributeError(f"function ordinal {name} not found" if isinstance(name, int) else f"function '{name.decode() if isinstance(name, bytes) else name}' not found")
            self._point(address, dll)
            self._parameters(args[1] if len(args) > 1 else None)
        elif isinstance(a, int) and len(args) > 1 and isinstance(args[1], str):
            self._vc_ = a
            self._parameters(args[2] if len(args) > 2 else None)
        elif isinstance(a, int):
            self._point(a, None)
        elif callable(a):
            self._callback(a)
        else:
            raise TypeError("argument must be callable or integer function address")

    def _point(self, address, keep):
        _rt.put(self._vb_, self._vo_, "P", address)
        _keep(self, self._vo_, keep)

    def _callback(self, f):
        types, _, restype, code, _, build, _ = type(self)._vsig_
        if types is None:
            raise TypeError("cannot construct instance of this class: no argtypes")
        if build is not None or restype is not None and _info(restype) is None:
            raise TypeError("invalid result type for callback function")
        codes = "".join(t._vi_.code if t._vi_.plain and t._vi_.code != "O" and not t._vi_.swap else "V" for t in types)
        address, h = _rt.callback(f, type(self)._flags_, code, codes, tuple(t._vi_.size for t in types), tuple(types), _received, _report)
        self._point(address, (h, f))

    def _parameters(self, flags):
        if flags is None:
            return
        types = type(self)._vsig_[0]
        if not isinstance(flags, tuple):
            raise TypeError("paramflags must be a tuple or None")
        if types is None or len(flags) != len(types):
            raise ValueError("paramflags must have the same length as argtypes")
        r = []
        for p, t in zip(flags, types):
            f = p[0] or 1
            if f not in (1, 2, 3, 4, 5):
                raise TypeError(f"paramflag value {f} not supported")
            if f == 2 and _info(t).kind not in "PA" and not (_info(t).code or "") in "zZP":
                raise TypeError(f"'out' parameter {len(r) + 1} must be a pointer type, not {t.__name__}")
            r.append((f, p[1] if len(p) > 1 else None, p[2:3]))
        self._vp_ = r

    def __bool__(self): return self._vc_ is not None or _rt.get(self._vb_, self._vo_, "P") is not None
    def __repr__(self): return f"<{type(self).__name__} object at {id(self):#x}>"

    @property
    def _sig(self): return self.__dict__.get("_vs_") or type(self)._vsig_

    @property
    def restype(self):
        return self._sig[2]

    @restype.setter
    def restype(self, t): self._vs_ = _signature(t, self._sig[0])

    @restype.deleter
    def restype(self): self._vs_ = _signature(type(self)._vsig_[2], self._sig[0])

    @property
    def argtypes(self): return self._sig[0]

    @argtypes.setter
    def argtypes(self, types): self._vs_ = _signature(self._sig[2], None if types is None else _checked(types))

    @argtypes.deleter
    def argtypes(self): self._vs_ = _signature(self._sig[2], type(self)._vsig_[0])

    @property
    def errcheck(self): return self.__dict__.get("_ve_")

    @errcheck.setter
    def errcheck(self, f):
        if not callable(f):
            raise TypeError("the errcheck attribute must be callable")
        self._ve_ = f

    @errcheck.deleter
    def errcheck(self): self._ve_ = None

    def __call__(self, *args, **kw):
        types, codes, restype, code, size, build, after = self.__dict__.get("_vs_") or type(self)._vsig_
        flags = type(self)._flags_
        address = _rt.get(self._vb_, self._vo_, "P")
        this = None
        if self.__dict__.get("_vc_") is not None:                 # a COM method
            if not args:
                raise ValueError("native com method call without 'this' parameter")
            this, args = args[0], args[1:]
            this = _rt.get(this._vb_, this._vo_, "P") if isinstance(this, _CData) else this
            if this is None:
                raise ValueError("NULL COM pointer access")
            address = _rt.get(None, _rt.get(None, this, "P") + self._vc_ * 8, "P")
        if address is None:
            raise OSError("exception: access violation reading 0x0000000000000000")
        out = None
        params = self.__dict__.get("_vp_")
        if params:
            args, out = self._collect(params, types, args, kw)
        elif kw and types is None:
            raise TypeError("call takes no keyword arguments")
        r = NotImplemented
        if codes is not None and this is None and len(args) == len(codes):
            r = _rt.call(address, flags, code, size, codes, args, True)
        if r is NotImplemented:
            r = self._slow(address, flags, code, size, types, args, this)
        if build is not None:
            r = _make(build, bytearray(r), 0) if code == "V" else self._built(build, r)
        if after is not None:
            r = after(r)
        check = self.__dict__.get("_ve_")
        if check is not None:
            v = check(r, self, args)
            if v is not args:
                return v
        if out:
            got = [args[n].__ctypes_from_outparam__() if f == 3 else args[n]._obj.__ctypes_from_outparam__() for n, f in out]
            return got[0] if len(got) == 1 else tuple(got)
        return r

    def _built(self, t, address):
        obj = _make(t, bytearray(t._vi_.size), 0)
        if t._vi_.kind == "s":
            obj.value = address
        else:
            _rt.put(obj._vb_, 0, "P", address)
        if t._vi_.kind == "F":
            obj._vs_, obj._vp_, obj._vc_, obj._ve_ = None, None, None, None
        return obj

    def _slow(self, address, flags, code, size, types, args, this):
        need = len(types) if types is not None else 0
        if types is not None:
            if flags & FUNCFLAG_CDECL:
                if len(args) < need:
                    raise TypeError(f"this function takes at least {need} argument{'' if need == 1 else 's'} ({len(args)} given)")
            elif len(args) != need:
                raise TypeError(f"this function takes {need} argument{'' if need == 1 else 's'} ({len(args)} given)")
        codes, values, alive = [], [], []
        if this is not None:
            codes.append("P")
            values.append(this)
        for n, v in enumerate(args):
            try:
                if n < need:
                    v = types[n].from_param(v)
                alive.append(v)
                c, x = _argument(v, n + 1)
            except Exception as e:
                raise ArgumentError(f"argument {n + 1}: {type(e).__name__}: {e}") from None
            codes.append(c)
            values.append(x)
        return _rt.call(address, flags, code, size, "".join(codes), tuple(values), False)

    def _collect(self, params, types, args, kw):
        r, out, given = [], [], 0
        used = 0
        for n, ((f, name, default), t) in enumerate(zip(params, types)):
            if f in (1, 3, 4, 5):
                if f in (4, 5) and not default:
                    r.append(0)
                    continue
                if given < len(args):
                    v = args[given]
                    given += 1
                elif name is not None and name in kw:
                    v = kw[name]
                    used += 1
                elif default:
                    v = default[0]
                else:
                    raise TypeError(f"required argument '{name}' missing" if name else "not enough arguments")
                if f == 3:
                    if not isinstance(v, _CData):
                        v = t._type_(v)
                    v = byref(v)
                    out.append((n, 2))
                r.append(v)
            elif default:
                r.append(default[0])
            else:
                if _info(t).kind == "A":
                    v = t()
                    out.append((n, 3))
                    r.append(v)
                    continue
                v = byref(t._type_())
                out.append((n, 2))
                r.append(v)
        if given < len(args) or used < len(kw):
            raise TypeError(f"call takes exactly {sum(1 for p in params if p[0] != 2)} arguments ({len(args) + len(kw)} given)")
        return tuple(r), out


# ---------- functions of the module ----------
def sizeof(x):
    if isinstance(x, _CData):
        return x.__dict__.get("_vz_") or x._vi_.size
    i = _info(x)
    if i is None:
        raise TypeError("this type has no size")
    return i.size


def alignment(x):
    i = x._vi_ if isinstance(x, _CData) else _info(x)
    if i is None:
        raise TypeError("no alignment info")
    return i.align


def addressof(x):
    if not isinstance(x, _CData):
        raise TypeError("invalid type")
    return _rt.addr(x._vb_, x._vo_)


def resize(x, size):
    if not isinstance(x, _CData):
        raise TypeError("excepted ctypes instance")
    if size < x._vi_.size:
        raise ValueError(f"minimum size is {x._vi_.size}")
    if x._vr_ is not x or x._vb_ is None:
        raise ValueError("Memory cannot be resized because this object doesn't own it")
    if size > len(x._vb_):
        x._vb_.extend(bytes(size - len(x._vb_)))
    x._vz_ = size


def get_errno(): return _rt.errno()
def set_errno(n): return _rt.errno(n)


def _cast(obj, _, t):
    i = _info(t)
    if i is None or i.kind not in "PF" and (i.code or " ") not in "sPzUZXO":
        raise TypeError(f"cast() argument 2 must be a pointer type, not {t.__name__ if isinstance(t, type) else type(t).__name__}")
    try:
        code, v = _argument(_pointer_param(_SimpleCData, "P", obj) if not isinstance(obj, CArgObject) else obj, 1)
        if code not in "PzZ":
            raise TypeError("wrong type")
    except (TypeError, AttributeError):
        raise ArgumentError("argument 1: TypeError: wrong type") from None
    r = t()
    if code == "P":
        _rt.put(r._vb_, 0, "P", v)
        _keep(r, 0, obj)
    else:
        _keep(r, 0, (_rt.put(r._vb_, 0, code, v), obj))
    return r


def _place(p):
    """The address p stands for, and what keeps it valid."""
    code, v = _argument(_pointer_param(_SimpleCData, "P", p), 1)
    if code == "P":
        return v or 0, p
    data = bytearray((v if code == "z" else _rt.wide(v)) + bytes(2 * _WCHAR))
    return _rt.addr(data, 0), data


def _string_at(p, size=-1):
    at, keep = _place(p)
    return _rt.text(None, at, -1, False) if size < 0 else _rt.read(None, at, size)


def _wstring_at(p, size=-1):
    at, keep = _place(p)
    return _rt.text(None, at, -1, True) if size < 0 else _rt.wide_text(at, size)


if _win:
    def get_last_error(): return _rt.last_error()
    def set_last_error(n): return _rt.last_error(n)

    def FormatError(code=None):
        return _rt.message(_rt.last_error() if code is None else code)

    def LoadLibrary(name, mode=0):
        h = _rt.load(name, mode)
        if h is None:
            raise FileNotFoundError(f"Could not find module '{name}' (or one of its dependencies). Try using the full path with constructor syntax.")
        return h

    def FreeLibrary(handle): _rt.free(handle)

    def _check_HRESULT(n):
        if n < 0:
            raise OSError(None, FormatError(n), None, n)
        return n

    _check_HRESULT = staticmethod(_check_HRESULT)
else:
    def dlopen(name, mode=RTLD_LOCAL): return _rt.load(name, mode)
    def dlclose(handle): _rt.free(handle)

    def dlsym(handle, name):
        p = _rt.symbol(handle, name)
        if p is None:
            raise OSError(f"undefined symbol: {name}")
        return p
