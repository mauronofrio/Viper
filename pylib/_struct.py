import _accel
import _viper

_STD = {"x": 1, "c": 1, "b": 1, "B": 1, "?": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 4, "L": 4, "q": 8, "Q": 8,
        "n": 8, "N": 8, "P": 8, "e": 2, "f": 4, "d": 8, "s": 1, "p": 1}
_cache = {}


class error(Exception):
    pass


def _parse(fmt):
    if isinstance(fmt, bytes):
        fmt = fmt.decode()
    r = _cache.get(fmt)
    if r is not None:
        return r
    order, align, body = "little", True, fmt
    if fmt[:1] and fmt[0] in "@=<>!":
        order, align, body = "big" if fmt[0] in ">!" else "little", fmt[0] == "@", fmt[1:]
    ops, off, num = [], 0, ""
    for c in body:
        if c.isspace():
            continue
        if c.isdigit():
            num += c
            continue
        if c not in _STD or (not align and c in "nNP"):
            raise error("bad char in struct format")
        n = int(num) if num else 1
        num = ""
        size = _STD[c]
        if align and size > 1:
            off = (off + size - 1) // size * size
        if c in "sp":
            ops.append((c, off, n))
            off += n
        else:
            for _ in range(n):
                if c != "x":
                    ops.append((c, off, size))
                off += size
    r = _cache[fmt] = (order, ops, off, _accel.struct_format(order == "big", ops, off))
    return r


def calcsize(fmt):
    return _parse(fmt)[2]


def pack(fmt, *args):
    order, ops, total, native = _parse(fmt)
    r = _accel.struct_pack(native, args)
    if r is not None:
        return r
    if len(args) != len(ops):
        raise error(f"pack expected {len(ops)} items for packing (got {len(args)})")
    out = bytearray(total)
    for (c, off, size), v in zip(ops, args):
        if c == "s":
            b = bytes(v)[:size]
            out[off:off + len(b)] = b
            continue
        if c == "p":
            b = bytes(v)[:min(size - 1, 255)]
            out[off] = len(b)
            out[off + 1:off + 1 + len(b)] = b
            continue
        if c == "c":
            out[off:off + 1] = v
            continue
        if c in "efd":
            b = _viper.float_bits(float(v), size).to_bytes(size, order)
        elif c == "?":
            b = b"\1" if v else b"\0"
        else:
            if not isinstance(v, int):
                if not hasattr(v, "__index__"):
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
    if isinstance(b, (bytes, bytearray, memoryview)):
        return b
    if not hasattr(type(b), "__buffer__"):
        raise TypeError(f"a bytes-like object is required, not '{type(b).__name__}'")
    return memoryview(b)


def unpack_from(fmt, buffer, offset=0):
    buffer = _bytes_like(buffer)
    _, _, total, native = _parse(fmt)
    if offset < 0:
        if offset + len(buffer) < 0:
            raise error(f"offset {offset} out of range for {len(buffer)}-byte buffer")
        offset += len(buffer)
    if len(buffer) - offset < total:
        raise error(f"unpack_from requires a buffer of at least {total + offset} bytes for unpacking {total} bytes "
                    f"at offset {offset} (actual buffer size is {len(buffer)})")
    return _accel.struct_unpack(native, buffer, offset)


def unpack(fmt, buffer):
    buffer = _bytes_like(buffer)
    _, _, n, native = _parse(fmt)
    if len(buffer) != n:
        raise error(f"unpack requires a buffer of {n} bytes")
    return _accel.struct_unpack(native, buffer, 0)


def iter_unpack(fmt, buffer):
    n = calcsize(fmt)
    if n == 0 or len(buffer) % n:
        raise error(f"iterative unpacking requires a buffer of a multiple of {n} bytes")
    for i in range(0, len(buffer), n):
        yield unpack_from(fmt, buffer, i)


def pack_into(fmt, buffer, offset, *args):
    b = pack(fmt, *args)
    buffer[offset:offset + len(b)] = b


def _clearcache():
    _cache.clear()


class Struct:
    def __init__(self, format):
        self.format, self.size = format, calcsize(format)

    def pack(self, *a): return pack(self.format, *a)
    def unpack(self, b): return unpack(self.format, b)
    def unpack_from(self, b, offset=0): return unpack_from(self.format, b, offset)
    def pack_into(self, b, offset, *a): return pack_into(self.format, b, offset, *a)
    def iter_unpack(self, b): return iter_unpack(self.format, b)
