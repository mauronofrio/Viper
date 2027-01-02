"""What pyOpenSSL uses of cffi, over the functions of OpenSSL: `ffi` and `lib` as cryptography has them.
The declarations come with the functions, from runtime/ext_ossl.cpp."""
import operator as _operator
import sys as _sys

import _ctypes_rt as _rt
import _ossl
import cryptography as _cryptography

_FLAGS = 24 if _sys.platform == "win32" else 8          # errno and the last error of Windows are kept after each call
_LONG = "l", "L"
_INTS = {"char": "c", "signed char": "b", "unsigned char": "B", "short": "h", "unsigned short": "H", "int": "i", "unsigned int": "I", "long": "l", "unsigned long": "L",
         "long long": "q", "unsigned long long": "Q", "size_t": "Q", "time_t": "q", "uint64_t": "Q", "uint32_t": "I", "uint8_t": "B", "BN_ULONG": "Q", "double": "d"}
_STRUCTS = {"EC_builtin_curve": (16, {"nid": ("int", 0), "comment": ("char *", 8)}), "SRTP_PROTECTION_PROFILE": (16, {"name": ("char *", 0), "id": ("unsigned long", 8)})}
_TYPEDEFS = {"pem_password_cb *": "int (*)(char *, int, int, void *)", "pem_password_cb": "int (*)(char *, int, int, void *)"}


class _Type:
    """kind: "int" (also double), "void", "pointer", "array", "function", "struct" or "opaque"."""
    __slots__ = ("kind", "name", "code", "size", "item", "length", "args")

    def __init__(self, kind, name, code="", size=0, item=None, length=None, args=()):
        self.kind, self.name, self.code, self.size, self.item, self.length, self.args = kind, name, code, size, item, length, args

    def __repr__(self): return f"<ctype '{self.name}'>"


_types = {}


def _split(s):
    r = []
    depth = start = 0
    for i, c in enumerate(s):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == "," and not depth:
            r.append(s[start:i])
            start = i + 1
    r.append(s[start:])
    return [x.strip() for x in r if x.strip() not in ("", "void")]


def _type(s):
    """The type that a declaration without a name means."""
    t = _types.get(s)
    if t is None:
        t = _types[s] = _made(s)
    return t


def _made(s):
    s = " ".join([x for x in s.replace("*", " * ").split() if x != "const"]).replace("* *", "**").replace("* *", "**").replace("( * )", "(*)")
    s = _TYPEDEFS.get(s, s)
    if s == "unsigned" or s.startswith("unsigned *"):
        s = "unsigned int" + s[8:]
    i = s.find("(*)")
    if i >= 0:
        args = s[i + 3:].strip()
        return _Type("function", s, "P", 8, _type(s[:i].strip()), None, [_type(x) for x in _split(args[1:-1])])
    if s.endswith("]"):
        i = s.index("[")
        item = _type(s[:i].strip())
        n = int(s[i + 1:-1]) if s[i + 1:-1].strip() else None
        return _Type("array", s, "", 0 if n is None else n * item.size, item, n)
    if s.endswith("*"):
        return _Type("pointer", s, "P", 8, _type(s[:-1].strip()))
    if s in _INTS:
        return _Type("int", s, _INTS[s], _rt.size(_INTS[s]))
    if s == "void":
        return _Type("void", s)
    if s in _STRUCTS:
        return _Type("struct", s, "", _STRUCTS[s][0])
    return _Type("opaque", s)


class CData:
    """A pointer, an array or a structure. address: where it points to, or where it is; owner: what must live as long."""
    __slots__ = ("type", "address", "owner", "length", "free", "__weakref__")

    def __init__(self, type, address, owner=None, length=None, free=None):
        self.type, self.address, self.owner, self.length, self.free = type, address, owner, length, free

    def __del__(self):
        free = self.free
        if free is not None:
            self.free = None
            free(CData(self.type, self.address, self.owner, self.length))

    def __repr__(self):
        return f"<cdata '{self.type.name}' " + (f"0x{self.address:x}>" if self.address else "NULL>")

    def __bool__(self): return self.address != 0
    def __eq__(self, other): return self.address == other.address if isinstance(other, CData) else NotImplemented
    def __ne__(self, other): return self.address != other.address if isinstance(other, CData) else NotImplemented
    def __hash__(self): return hash(self.address)
    def __enter__(self): return self
    def __exit__(self, *exc): return None

    def __len__(self):
        if self.type.kind != "array":
            raise TypeError(f"cdata of type '{self.type.name}' has no len()")
        return self.length

    def _place(self, i):
        item = self.type.item
        if self.type.kind not in ("pointer", "array") or not item.size:
            raise TypeError(f"cdata of type '{self.type.name}' cannot be indexed")
        i = _operator.index(i)
        if self.length is not None and not 0 <= i < self.length:
            raise IndexError(f"index too large for cdata '{self.type.name}' (expected {i} < {self.length})" if i >= 0 else "negative index")
        if not self.address:
            raise RuntimeError(f"cannot dereference null pointer from cdata '{self.type.name}'")
        return self.address + i * item.size, item

    def __getitem__(self, i):
        at, item = self._place(i)
        return _load(at, item, self)

    def __setitem__(self, i, value):
        at, item = self._place(i)
        _save(at, item, value)

    def __iter__(self): return iter([self[i] for i in range(len(self))])

    def __add__(self, n):
        item = self.type.item
        if self.type.kind not in ("pointer", "array") or not (item.size or item.kind == "void"):
            raise TypeError(f"cannot add a cdata '{self.type.name}' and a number")
        return CData(_type(item.name + " *"), self.address + _operator.index(n) * (item.size or 1), self)

    def __sub__(self, n):
        if isinstance(n, CData):
            return (self.address - n.address) // (self.type.item.size or 1)
        return self + -_operator.index(n)

    def __getattr__(self, name):
        t = self.type
        if t.kind == "pointer":
            t = t.item
        field = _STRUCTS[t.name][1].get(name) if t.kind == "struct" else None
        if field is None:
            raise AttributeError(f"cdata '{self.type.name}' has no field '{name}'")
        return _load(self.address + field[1], _type(field[0]), self)


def _load(at, t, owner=None):
    if t.kind == "int":
        return _rt.get(None, at, t.code)
    if t.kind == "struct":
        return CData(t, at, owner)
    return CData(t, _rt.get(None, at, "P") or 0)


def _save(at, t, value):
    if t.kind == "struct":
        raise TypeError("a structure cannot be assigned")
    v, code = _converted(value, t)
    if code == "z":
        raise TypeError(f"initializer for ctype '{t.name}' must be a cdata pointer, not bytes")
    _rt.put(None, at, code, v)


def _bytes_like(t):
    return t.kind == "void" or t.kind == "int" and t.size == 1


def _converted(value, t):
    """(what _ctypes_rt takes, its code)"""
    if t.kind == "int":
        if t.code == "c":
            if isinstance(value, bytes) and len(value) == 1:
                return value, "c"
            raise TypeError(f"initializer for ctype 'char' must be a bytes of length 1, not {type(value).__name__}")
        if t.code == "d":
            return float(value), "d"
        if isinstance(value, (CData, float)):
            raise TypeError(f"an integer is required for ctype '{t.name}'")
        n = _operator.index(value)
        bits = t.size * 8
        if not (0 <= n < 1 << bits if t.code in "BHILQ" else -(1 << bits - 1) <= n < 1 << bits - 1):
            raise OverflowError(f"integer {n} does not fit '{t.name}'")
        return n, t.code
    if isinstance(value, CData):
        given = value.type
        if value.address and t.kind == "pointer":
            a, b = t.item, given.item if given.kind in ("pointer", "array") else None
            if b is None and given.kind != "function" or b is not None and a.name != b.name and a.kind != "void" and b.kind != "void" and not (_bytes_like(a) and _bytes_like(b)):
                raise TypeError(f"initializer for ctype '{t.name}' must be a pointer to same type, not cdata '{given.name}'")
        return value.address, "P"
    if isinstance(value, bytes) and t.kind == "pointer" and _bytes_like(t.item):
        return value, "z"
    if t.kind == "function" and isinstance(value, Function):
        return value.address, "P"
    raise TypeError(f"initializer for ctype '{t.name}' must be a cdata pointer, not {type(value).__name__}")


class Function:
    __slots__ = ("__name__", "address", "result", "args", "code")

    def __init__(self, name, declared, address):
        self.__name__ = name
        self.address = address
        i = declared.index(" (")
        self.result = _type(declared[:i])
        self.args = [_type(x) for x in _split(declared[i + 2:-1])]
        self.code = self.result.code

    def __repr__(self): return f"<built-in method {self.__name__} of Lib object>"

    def __call__(self, *args):
        types = self.args
        if len(args) != len(types):
            raise TypeError(f"{self.__name__}() takes {'exactly one argument' if len(types) == 1 else 'no arguments' if not types else f'exactly {len(types)} arguments'} ({len(args)} given)" if types else f"{self.__name__}() takes no arguments ({len(args)} given)")
        values = []
        codes = ""
        for v, t in zip(args, types):
            v, c = _converted(v, t)
            values.append(v)
            codes += c
        r = _rt.call(self.address, _FLAGS, self.code, self.result.size, codes, tuple(values), False)
        if self.code == "P":
            return CData(self.result, r or 0)
        return r


def _report(stage, function, e):
    _sys.stderr.write(f"From cffi callback {function!r}:\n")
    _sys.excepthook(type(e), e, e.__traceback__)


class Buffer:
    """The bytes at an address."""
    __slots__ = ("data", "size")

    def __init__(self, data, size):
        self.data, self.size = data, size

    def __len__(self): return self.size

    def _range(self, i):
        start, stop, step = i.indices(self.size)
        if step != 1:
            raise ValueError("a buffer has no steps")
        return start, max(0, stop - start)

    def __getitem__(self, i):
        if isinstance(i, slice):
            start, n = self._range(i)
            return _rt.read(None, self.data.address + start, n) if n else b""
        i = _operator.index(i)
        if i < 0:
            i += self.size
        if not 0 <= i < self.size:
            raise IndexError("index out of bounds")
        return _rt.read(None, self.data.address + i, 1)

    def __setitem__(self, i, value):
        if not isinstance(i, slice):
            i = slice(i, i + 1)
        start, n = self._range(i)
        value = bytes(value)
        if len(value) != n:
            raise ValueError("right operand length must match slice length")
        if n:
            _rt.write(None, self.data.address + start, value)

    def __iter__(self): return iter([self[i] for i in range(self.size)])
    def __buffer__(self, flags): return memoryview(self[:])


_handles = {}


def _forget(handle): _handles.pop(handle.address, None)


class FFI:
    CData = CData
    buffer_type = Buffer
    NULL = CData(_type("void *"), 0)

    def new(self, declared, init=None):
        t = _type(declared)
        if t.kind == "array":
            n = t.length
            if n is None:
                n = len(init) + (t.item.size == 1) if isinstance(init, (bytes, list, tuple)) else _operator.index(init)
                if not isinstance(init, (bytes, list, tuple)):
                    init = None
            size = n * t.item.size
        elif t.kind == "pointer" and t.item.size:
            n = None
            size = t.item.size
        else:
            raise TypeError(f"cannot make a '{t.name}'")
        memory = bytearray(size + 8)
        r = CData(t, _rt.addr(memory, 0), memory, n)
        if isinstance(init, bytes) and t.kind == "array":
            if len(init) > n:
                raise IndexError(f"initializer bytes is too long for '{t.name}' (got {len(init)} characters)")
            memory[:len(init)] = init
        elif isinstance(init, (list, tuple)):
            for i, x in enumerate(init):
                r[i] = x
        elif init is not None:
            r[0] = init
        return r

    def new_allocator(self, alloc=None, free=None, should_clear_after_alloc=True):
        if alloc is not None or free is not None:
            raise NotImplementedError("ffi.new_allocator() with functions of its own is not supported by Viper")
        return self.new

    def gc(self, cdata, destructor, size=0):
        if destructor is None:
            cdata.free = None
            return None
        return CData(cdata.type, cdata.address, cdata, cdata.length, destructor)

    def cast(self, declared, value):
        t = _type(declared)
        if t.kind == "int":
            raise NotImplementedError("ffi.cast() to a number is not supported by Viper")
        return CData(t, value.address, value) if isinstance(value, CData) else CData(t, _operator.index(value))

    def string(self, cdata, maxlen=-1):
        if cdata.type.kind not in ("pointer", "array") or not _bytes_like(cdata.type.item):
            raise TypeError(f"string(): unexpected cdata type '{cdata.type.name}'")
        if not cdata.address:
            raise RuntimeError(f"cannot use string() on {cdata!r}")
        if maxlen < 0 and cdata.length is not None:
            maxlen = cdata.length
        return _rt.text(None, cdata.address, maxlen, False)

    def buffer(self, cdata, size=-1):
        if size < 0:
            size = cdata.type.item.size * (1 if cdata.length is None else cdata.length)
        return Buffer(cdata, size)

    def from_buffer(self, data):
        if isinstance(data, CData):
            return data
        if isinstance(data, str):
            raise TypeError("from_buffer() cannot return the address of a unicode object")
        if type(data) is not bytes:
            try:
                data = bytes(memoryview(data))
            except TypeError:
                raise TypeError(f"a bytes-like object is required, not '{type(data).__name__}'") from None
        return CData(_type("char[]"), _rt.addr(data, 0), data, len(data))

    def callback(self, declared, function=None, error=None, onerror=None):
        if function is None:
            return lambda f: self.callback(declared, f, error, onerror)
        t = _type(declared)
        types, result = t.args, t.item

        def enter(*args):
            r = function(*[CData(x, v or 0) if x.code == "P" else v for v, x in zip(args, types)])
            if result.kind == "void":
                return None
            return _converted(r, result)[0]
        address, handle = _rt.callback(enter, _FLAGS, result.code, "".join([x.code for x in types]), (8,) * len(types), (None,) * len(types), None, _report)
        return CData(t, address, (handle, enter))

    def new_handle(self, x):
        memory = bytearray(8)
        r = CData(_type("void *"), _rt.addr(memory, 0), memory, None, _forget)
        _handles[r.address] = x
        return r

    def from_handle(self, cdata):
        if cdata.address not in _handles:
            raise RuntimeError("cannot use from_handle() on NULL pointer" if not cdata.address else "ffi.from_handle(): dead or bogus handle object")
        return _handles[cdata.address]

    def sizeof(self, x):
        t = x.type if isinstance(x, CData) else _type(x)
        return t.item.size * x.length if t.kind == "array" and isinstance(x, CData) else t.size

    @property
    def errno(self): return _rt.errno()

    @errno.setter
    def errno(self, n): _rt.errno(n)

    def getwinerror(self, code=-1):
        code = _rt.last_error() if code == -1 else code
        return code, _rt.message(code)


class Lib:
    """Each name is made when it is first asked for."""
    def __getattr__(self, name):
        found = _ossl.function(name)
        if found is not None:
            found = Function(name, *found)
        else:
            found = _ossl.constant(name)
            if found is None:
                raise AttributeError(f"cffi library '_openssl' has no function, constant or global variable named '{name}'")
        setattr(self, name, found)
        return found

    def __dir__(self): return sorted({*_ossl.names(), *self.__dict__})


ffi, lib = FFI(), Lib()
lib.CRYPTOGRAPHY_PACKAGE_VERSION = ffi.new("char[]", _cryptography.__version__.encode())
for _n in ("PRIME_CHECKS", "UNEXPECTED_EOF_WHILE_READING", "EVP_PKEY_DHX", "IMPLICIT_RSA_REJECTION", "SSL_ST", "TLS_ST", "TLSv1_3_FUNCTIONS", "TLSv1_3_HS_FUNCTIONS", "SSL_VERIFY_CLIENT_POST_HANDSHAKE", "SIGALGS", "PSK", "PSK_TLSv1_3",
           "VERIFIED_CHAIN", "KEYLOG", "SSL_COOKIE", "SSL_OP_IGNORE_UNEXPECTED_EOF", "SET_CERT_CB", "GET_EXTMS_SUPPORT", "SRTP", "DTLS_GET_DATA_MTU"):
    setattr(lib, "Cryptography_HAS_" + _n, 1)
for _n in ("NEXTPROTONEG", "CUSTOM_EXT", "ENGINE"):
    setattr(lib, "Cryptography_HAS_" + _n, 0)
lib.Cryptography_HAS_SSL_GET0_GROUP_NAME = int(_ossl.function("SSL_get0_group_name") is not None)
