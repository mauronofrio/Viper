import sys

import _accel
import _viper
from _operator import index as _index

_STD = {"x": 1, "c": 1, "b": 1, "B": 1, "?": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 4, "L": 4, "q": 8, "Q": 8,
        "n": 8, "N": 8, "P": 8, "e": 2, "f": 4, "d": 8, "s": 1, "p": 1}
_LONG = 4 if sys.platform == "win32" else 8     # of the C compiler: only without a byte order
_cache = {}


class error(Exception):
    pass


_MOST = 0x7FFFFFFFFFFFFFFF


def _layout(fmt):
    """Byte order, (code, offset, size, count) of every item, whole size, number of values."""
    if isinstance(fmt, bytes):
        fmt = fmt.decode("ascii")
    elif not isinstance(fmt, str):
        raise TypeError(f"Struct() argument 1 must be a str or bytes object, not {type(fmt).__name__}")
    r = _cache.get(fmt)
    if r is not None:
        return r
    if "\0" in fmt:
        raise error("embedded null character")
    order, align, body = "little", True, fmt
    if fmt[:1] and fmt[0] in "@=<>!":
        order, align, body = "big" if fmt[0] in ">!" else "little", fmt[0] == "@", fmt[1:]
    groups, off, num, values = [], 0, "", 0
    for c in body:
        if c.isspace():
            if num:
                raise error("bad char in struct format")
            continue
        if "0" <= c <= "9":
            num += c
            continue
        if c not in _STD or (not align and c in "nNP"):
            raise error("bad char in struct format")
        if len(num.lstrip("0")) > 19:
            raise error("total struct size too long")
        n = int(num) if num else 1
        num = ""
        size = _LONG if align and c in "lL" else _STD[c]
        if align and size > 1:
            off = (off + size - 1) // size * size
        if off + size * n > _MOST:
            raise error("total struct size too long")
        if c in "sp":
            groups.append((c, off, n, 1))
            values += 1
        elif c != "x" and n:
            groups.append((c, off, size, n))
            values += n
        off += size * n
    if num:
        raise error("repeat count given without format specifier")
    if len(_cache) >= 100:
        _cache.clear()
    r = _cache[fmt] = [order, groups, off, values, None]
    return r


def _native(lay):
    if lay[4] is None:
        ops = [(c, off + i * size, size) for c, off, size, n in lay[1] for i in range(n)]
        lay[4] = _accel.struct_format(lay[0] == "big", ops, lay[2])
    return lay[4]


def calcsize(fmt):
    return _layout(fmt)[2]


def pack(fmt, *args):
    lay = _layout(fmt)
    order, groups, total, values, _ = lay
    if len(args) != values:
        raise error(f"pack expected {values} items for packing (got {len(args)})")
    r = _accel.struct_pack(_native(lay), args)
    if r is not None:
        return r
    ops = [(c, off + i * size, size) for c, off, size, n in groups for i in range(n)]
    out = bytearray(total)
    for (c, off, size), v in zip(ops, args):
        if c == "s":
            if not isinstance(v, (bytes, bytearray)):
                raise error("argument for 's' must be a bytes object")
            b = v[:size]
            out[off:off + len(b)] = b
            continue
        if c == "p":
            if not isinstance(v, (bytes, bytearray)):
                raise error("argument for 'p' must be a bytes object")
            if not size:
                continue
            b = v[:size - 1]
            out[off] = min(len(b), 255)
            out[off + 1:off + 1 + len(b)] = b
            continue
        if c == "c":
            if not isinstance(v, (bytes, bytearray)) or len(v) != 1:
                raise error("char format requires a bytes object of length 1")
            out[off:off + 1] = v
            continue
        if c in "efd":
            try:
                v = v if isinstance(v, float) else v.__float__() if isinstance(v, int) or hasattr(type(v), "__float__") else float(v.__index__())
            except (AttributeError, OverflowError):
                raise error("required argument is not a float") from None
            if c == "f" and abs(v) > 3.4028235677973366e38 and fmt[:1] not in ("=", "<", ">", "!", b"=", b"<", b">", b"!"):
                v = v * float("inf")               # the native format does what C does
            b = _viper.float_bits(v, size).to_bytes(size, order)
        elif c == "?":
            b = b"\1" if v else b"\0"
        else:
            if not isinstance(v, int):
                if v is None or not hasattr(v, "__index__"):
                    raise error("required argument is not an integer")
                v = v.__index__()
            signed = c in "bhilqn"
            lo, hi = (-(1 << 8 * size - 1), (1 << 8 * size - 1) - 1) if signed else (0, (1 << 8 * size) - 1)
            if not lo <= v <= hi:
                raise error(f"'{c}' format requires {lo} <= number <= {hi}")
            b = v.to_bytes(size, order, signed=signed)
        out[off:off + size] = b
    return bytes(out)


def _bytes_like(b):
    if isinstance(b, (bytes, bytearray)):
        return b
    if isinstance(b, memoryview):
        return b if b.itemsize == 1 else b.cast("B")
    if not hasattr(type(b), "__buffer__"):
        raise TypeError(f"a bytes-like object is required, not '{type(b).__name__}'")
    b = memoryview(b)
    return b if b.itemsize == 1 else b.cast("B")


def unpack_from(fmt, buffer, offset=0):
    buffer = _bytes_like(buffer)
    lay = _layout(fmt)
    total = lay[2]
    offset = _index(offset)
    if offset < 0:
        if offset + total > 0:
            raise error(f"not enough data to unpack {total} bytes at offset {offset}")
        if offset + len(buffer) < 0:
            raise error(f"offset {offset} out of range for {len(buffer)}-byte buffer")
        offset += len(buffer)
    if len(buffer) - offset < total:
        raise error(f"unpack_from requires a buffer of at least {total + offset} bytes for unpacking {total} bytes "
                    f"at offset {offset} (actual buffer size is {len(buffer)})")
    return _accel.struct_unpack(_native(lay), buffer, offset)


def unpack(fmt, buffer):
    buffer = _bytes_like(buffer)
    lay = _layout(fmt)
    n = lay[2]
    if len(buffer) != n:
        raise error(f"unpack requires a buffer of {n} bytes")
    return _accel.struct_unpack(_native(lay), buffer, 0)


def iter_unpack(fmt, buffer):
    lay, buffer = _layout(fmt), _bytes_like(buffer)
    n = lay[2]
    if n == 0:
        raise error("cannot iteratively unpack with a struct of length 0")
    if len(buffer) % n:
        raise error(f"iterative unpacking requires a buffer of a multiple of {n} bytes")
    return _accel.struct_iterator(_native(lay), buffer if isinstance(buffer, bytes) else bytes(buffer))


def _format_of(fmt):
    lay = _layout(fmt)
    return _native(lay) if lay[3] <= 10000 else None       # with more values the list of them would take too much room


def pack_into(fmt, buffer, offset, *args):
    if not isinstance(buffer, (bytearray, memoryview)):
        if isinstance(buffer, bytes) or not hasattr(type(buffer), "__buffer__"):
            raise TypeError(f"argument must be read-write bytes-like object, not {type(buffer).__name__}")
        buffer = memoryview(buffer)
    if isinstance(buffer, memoryview):
        if buffer.readonly:
            raise TypeError("argument must be read-write bytes-like object, not memoryview")
        if buffer.format != "B" or buffer.ndim != 1:
            buffer = buffer.cast("B")
    size, whole = calcsize(fmt), len(buffer)
    if offset < 0:
        if offset + size > 0:
            raise error(f"no space to pack {size} bytes at offset {offset}")
        if offset + whole < 0:
            raise error(f"offset {offset} out of range for {whole}-byte buffer")
        offset += whole
    if whole - offset < size:
        raise error(f"pack_into requires a buffer of at least {offset + size} bytes for packing {size} bytes at offset {offset} (actual buffer size is {whole})")
    buffer[offset:offset + size] = pack(fmt, *args)


def _clearcache():
    _cache.clear()


class Struct:
    def __init__(self, format):
        self.size = calcsize(format)
        self.format = format.decode("ascii") if isinstance(format, bytes) else format

    def pack(self, *a): return pack(self.format, *a)
    def unpack(self, b): return unpack(self.format, b)
    def unpack_from(self, buffer, offset=0): return unpack_from(self.format, buffer, offset)
    def pack_into(self, b, offset, *a): return pack_into(self.format, b, offset, *a)
    def iter_unpack(self, b): return iter_unpack(self.format, b)
    def __repr__(self): return f"{type(self).__name__}({self.format!r})"


pack, unpack, unpack_from, calcsize = _accel.struct_setup(Struct, pack, unpack, unpack_from, calcsize, _format_of)
