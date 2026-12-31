"""The compiled half of uuid_utils 1 (Copyright (c) Amin Alaee, BSD-3-Clause license: see LICENSE), made for Viper."""
import hashlib as _hashlib
import os as _os
import re as _re
import time as _time
import uuid as _uuid

__version__ = "0"

RESERVED_NCS = "reserved for NCS compatibility"
RFC_4122 = "specified in RFC 4122"
RESERVED_MICROSOFT = "reserved for Microsoft compatibility"
RESERVED_FUTURE = "reserved for future definition"

_H = "[0-9a-fA-F]"
_dashed = f"{_H}{{8}}-{_H}{{4}}-{_H}{{4}}-{_H}{{4}}-{_H}{{12}}"
_form = _re.compile(rf"(?:{_H}{{32}}|{_dashed}|\{{{_dashed}\}}|urn:uuid:{_dashed})\Z")
_EPOCH = 0x01B21DD213814000             # 1970, in tenths of a microsecond since 1582


def _number(x, bits):
    if not hasattr(x, "__index__"):
        raise TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer")
    x = x.__index__()
    if bits == 128:
        if x < 0:
            raise OverflowError("can't convert negative int to unsigned")
        if x >> 128:
            raise OverflowError("int too big to convert")
    elif bits == 64:
        if x < 0:
            raise OverflowError("can't convert negative int to unsigned")
        if x >> 64:
            raise OverflowError("int too big to convert")
    elif not 0 <= x < 1 << bits:
        raise OverflowError("number too large to fit in target type" if x > 0 else "out of range integral type conversion attempted")
    return x


def _is(x, t):
    if not isinstance(x, t):
        raise TypeError(f"'{type(x).__name__}' object is not an instance of '{t.__name__}'")
    return x


def _sixteen(x):
    if len(_is(x, bytes)) != 16:
        raise ValueError(f"expected a sequence of length 16 (got {len(x)})")
    return x


def _with_version(n, version):
    return n & ~(0xF000 << 64) & ~(0xC000 << 48) | version << 76 | 0x8000 << 48


class UUID:
    __module__ = "uuid_utils"
    __slots__ = ("_n",)
    _safe_uuid_unknown = _uuid.SafeUUID.unknown

    def __new__(cls, hex=None, bytes=None, bytes_le=None, fields=None, int=None, version=None):
        if hex is not None:
            _is(hex, str)
        if bytes is not None:
            _is(bytes, _bytes)
        if bytes_le is not None:
            _is(bytes_le, _bytes)
        if fields is not None:
            if len(_is(fields, tuple)) != 6:
                raise ValueError(f"expected tuple of length 6, but got tuple of length {len(fields)}")
            fields = [_number(x, b) for x, b in zip(fields, (32, 16, 16, 8, 8, 64))]
        if int is not None:
            int = _number(int, 128)
        if version is not None:
            version = _number(version, 8)
        if (hex, bytes, bytes_le, fields, int).count(None) != 4:
            raise TypeError("one of the hex, bytes, bytes_le, fields, or int arguments must be given")
        if hex is not None:
            n = _parse(hex)
        elif bytes is not None:
            n = _int.from_bytes(_sixteen(bytes), "big")
        elif bytes_le is not None:
            b = _sixteen(bytes_le)
            n = _int.from_bytes(b[3::-1] + b[5:3:-1] + b[7:5:-1] + b[8:], "big")
        elif fields is not None:
            n = _fields(fields)
        else:
            n = int
        if version is not None:
            if not 1 <= version <= 8:
                raise ValueError("illegal version number.")
            n = _with_version(n, version)
        self = object.__new__(cls)
        _put(self, "_n", n)
        return self

    def __int__(self):
        return self._n

    def __str__(self):
        h = "%032x" % self._n
        return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"

    def __repr__(self):
        return f"UUID('{UUID.__str__(self)}')"

    def __eq__(self, other):
        return self._n == other._n if isinstance(other, UUID) else NotImplemented

    def __lt__(self, other):
        return self._n < other._n if isinstance(other, UUID) else NotImplemented

    def __le__(self, other):
        return self._n <= other._n if isinstance(other, UUID) else NotImplemented

    def __gt__(self, other):
        return self._n > other._n if isinstance(other, UUID) else NotImplemented

    def __ge__(self, other):
        return self._n >= other._n if isinstance(other, UUID) else NotImplemented

    def __hash__(self):
        return hash(self._n)

    def __setattr__(self, name, value):
        raise TypeError("UUID objects are immutable")

    def __getnewargs__(self):
        return (UUID.__str__(self),)

    def __getstate__(self):
        return None

    def __deepcopy__(self, memo):
        return _of(self._n)

    def set_version(self, version):
        if not 1 <= _number(version, 8) <= 8:
            raise ValueError("illegal version number.")
        return _of(_with_version(self._n, version))

    @staticmethod
    def from_hex(hex):
        return _of(_parse(_is(hex, str)))

    @staticmethod
    def from_bytes(bytes):
        return UUID(bytes=bytes)

    @staticmethod
    def from_bytes_le(bytes):
        return UUID(bytes_le=bytes)

    @staticmethod
    def from_fields(fields):
        return UUID(fields=fields)

    @staticmethod
    def from_int(int):
        return _of(_number(int, 128))

    hex = property(lambda self: "%032x" % self._n)
    int = property(lambda self: self._n)
    urn = property(lambda self: "urn:uuid:" + UUID.__str__(self))
    node = property(lambda self: self._n & 0xffffffffffff)
    time_low = property(lambda self: self._n >> 96)
    time_mid = property(lambda self: self._n >> 80 & 0xffff)
    time_hi_version = property(lambda self: self._n >> 64 & 0xffff)
    clock_seq_hi_variant = property(lambda self: self._n >> 56 & 0xff)
    clock_seq_low = property(lambda self: self._n >> 48 & 0xff)
    clock_seq = property(lambda self: self._n >> 48 & 0x3fff)
    is_safe = property(lambda self: type(self)._safe_uuid_unknown)

    @property
    def version(self):
        return self._n >> 76 & 15 if self._n >> 62 & 3 == 2 else None

    @property
    def variant(self):
        top = self._n >> 61 & 7
        return RESERVED_NCS if top < 4 else RFC_4122 if top < 6 else RESERVED_MICROSOFT if top == 6 else RESERVED_FUTURE

    @property
    def time(self):
        n, v = self._n, self.version
        if v == 6:
            return n >> 96 << 28 | (n >> 80 & 0xffff) << 12 | n >> 64 & 0xfff
        if v == 7:
            return n >> 80
        return (n >> 64 & 0xfff) << 48 | (n >> 80 & 0xffff) << 32 | n >> 96

    @property
    def timestamp(self):
        n, v = self._n, self._n >> 76 & 15
        if v == 7:
            return n >> 80
        if v == 6:
            ticks = n >> 96 << 28 | (n >> 80 & 0xffff) << 12 | n >> 64 & 0xfff
        elif v == 1:
            ticks = (n >> 64 & 0xfff) << 48 | (n >> 80 & 0xffff) << 32 | n >> 96
        else:
            raise ValueError("UUID version should be one of (v1, v6 or v7).")
        return (ticks - _EPOCH) % (1 << 64) // 10000

    @property
    def fields(self):
        n = self._n
        return n >> 96, n >> 80 & 0xffff, n >> 64 & 0xffff, n >> 56 & 0xff, n >> 48 & 0xff, n & 0xffffffffffff

    @property
    def bytes_le(self):
        b = self._n.to_bytes(16, "big")
        return b[3::-1] + b[5:3:-1] + b[7:5:-1] + b[8:]

    @property
    def bytes(self):
        return self._n.to_bytes(16, "big")


_int, _bytes, _put = int, bytes, object.__setattr__


def _of(n):
    u = object.__new__(UUID)
    _put(u, "_n", n)
    return u


def _parse(s):
    if not _form.match(s):
        raise ValueError("badly formed hexadecimal UUID string")
    return int((s[9:] if s[0] in "uU" else s.strip("{}")).replace("-", ""), 16)


def _fields(f):
    if f[5] >> 48:
        raise ValueError("field 6 out of range (need a 48-bit value)")
    return f[0] << 96 | f[1] << 80 | f[2] << 64 | f[3] << 56 | f[4] << 48 | f[5]


_node = None


def getnode():
    global _node
    if _node is None:
        _node = _uuid.getnode()
    return _node


_clock = _last = None


def _when(node, clock_seq, checked):
    """Tenths of a microsecond since 1582, sequence number and node."""
    global _clock, _last
    node = getnode() if node is None else _number(node, 64)
    if node >> 48:
        if checked:
            raise ValueError("field 6 out of range (need a 48-bit value)")
        node &= 0xffffffffffff
    clock_seq = None if clock_seq is None else _number(clock_seq, 64)
    ticks = _time.time_ns() // 100 + _EPOCH
    if clock_seq is None:                # another number whenever the clock has not moved
        if _clock is None:
            _clock = int.from_bytes(_os.urandom(2), "big")
        elif ticks <= _last:
            _clock += 1
        _last = ticks
        clock_seq = _clock
    return ticks, clock_seq & 0x3fff, node


def uuid1(node=None, clock_seq=None):
    t, c, node = _when(node, clock_seq, True)
    return _of(_with_version((t & 0xffffffff) << 96 | (t >> 32 & 0xffff) << 80 | (t >> 48 & 0xfff) << 64 | c << 48 | node, 1))


def uuid6(node=None, clock_seq=None):
    t, c, node = _when(node, clock_seq, False)
    return _of(_with_version((t >> 28 & 0xffffffff) << 96 | (t >> 12 & 0xffff) << 80 | (t & 0xfff) << 64 | c << 48 | node, 6))


def _named(namespace, name, make, version):
    if not isinstance(namespace, (UUID, _uuid.UUID)):
        raise TypeError("namespace must be a uuid_utils.UUID or uuid.UUID")
    if isinstance(name, str):
        name = name.encode()
    elif not isinstance(name, (bytes, bytearray, list, tuple)):
        t = type(name).__name__
        raise TypeError("failed to extract enum StringOrBytes ('str | bytes')\n"
                        f"- variant String (str): TypeError: failed to extract field StringOrBytes::String.0, caused by TypeError: '{t}' object is not an instance of 'str'\n"
                        f"- variant Bytes (bytes): TypeError: failed to extract field StringOrBytes::Bytes.0, caused by TypeError: '{t}' object is not an instance of 'Sequence'")
    return _of(_with_version(int.from_bytes(make(namespace.int.to_bytes(16, "big") + bytes(name)).digest()[:16], "big"), version))


def uuid3(namespace, name):
    return _named(namespace, name, _hashlib.md5, 3)


def uuid5(namespace, name):
    return _named(namespace, name, _hashlib.sha1, 5)


def _uuid4_int():
    return _with_version(int.from_bytes(_os.urandom(16), "big"), 4)


def uuid4():
    return _of(_uuid4_int())


_ms = _count = 0


def _uuid7_int(*, nanoseconds=None):
    global _ms, _count
    if nanoseconds is not None:
        return _with_version((_number(nanoseconds, 128) // 1000000 & 0xffffffffffff) << 80 | int.from_bytes(_os.urandom(10), "big"), 7)
    r = int.from_bytes(_os.urandom(10), "big")
    ms = _time.time_ns() // 1000000
    if ms > _ms:                         # 42 bits that grow within a millisecond, and start from less than half
        _ms, _count = ms, r >> 32 & 0x1ffffffffff
    else:
        _count += 1
        if _count >> 42:
            _ms, _count = _ms + 1, r >> 32 & 0x1ffffffffff
    return _ms << 80 | 7 << 76 | _count >> 30 << 64 | 2 << 62 | (_count & 0x3fffffff) << 32 | r & 0xffffffff


def uuid7(*, nanoseconds=None):
    return _of(_uuid7_int(nanoseconds=nanoseconds))


def uuid8(a=None, b=None, c=None):
    r = _os.urandom(16)
    a = int.from_bytes(r[:6], "big") if a is None else _number(a, 64) & 0xffffffffffff
    b = int.from_bytes(r[6:8], "big") & 0xfff if b is None else _number(b, 64) & 0xfff
    c = int.from_bytes(r[8:], "big") & 0x3fffffffffffffff if c is None else _number(c, 64) & 0x3fffffffffffffff
    return _of(_with_version(a << 80 | b << 64 | c, 8))


def reseed():
    pass


NAMESPACE_DNS, NAMESPACE_URL, NAMESPACE_OID, NAMESPACE_X500 = (_of(x.int) for x in (_uuid.NAMESPACE_DNS, _uuid.NAMESPACE_URL, _uuid.NAMESPACE_OID, _uuid.NAMESPACE_X500))
NIL, MAX = _of(0), _of((1 << 128) - 1)
