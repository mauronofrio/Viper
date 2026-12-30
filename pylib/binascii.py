import _accel
import _viper
from _operator import index as _index


class Error(ValueError):
    pass


class Incomplete(Exception):
    pass


_none = object()
_encode = _accel.b64_encode
_B64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_REV = {c: i for i, c in enumerate(_B64)}


def _ascii(s):
    if isinstance(s, str):
        if not s.isascii():
            raise ValueError("string argument should contain only ASCII characters")
        return s.encode("ascii")
    try:
        return _viper.buffer(s, "argument should be bytes, buffer or ASCII string, not '%s'")
    except BufferError:
        raise TypeError(f"argument should be bytes, buffer or ASCII string, not '{type(s).__name__}'") from None


def b2a_base64(data=_none, /, *, newline=True):
    if type(data) is bytes:
        return _encode(data, newline)
    if data is _none:
        raise TypeError("b2a_base64() takes exactly 1 positional argument (0 given)")
    return _encode(_viper.buffer(data), newline)


def a2b_base64(s, /, *, strict_mode=False):
    s = _ascii(s)
    r = None if strict_mode else _accel.b64_decode(s)
    if r is not None:
        return r
    if strict_mode and s[:1] == b"=":
        raise Error("Leading padding not allowed")
    out, acc, bits, n, pad, started = bytearray(), 0, 0, 0, 0, False
    for i, c in enumerate(s):
        if c == 61:
            started = True
            if strict_mode and n % 4 == 0:
                raise Error("Excess padding not allowed")
            if n % 4 >= 2:
                pad += 1
                if n % 4 + pad >= 4:
                    if strict_mode and i + 1 < len(s):
                        raise Error("Excess data after padding")
                    return bytes(out)
            continue
        v = _REV.get(c)
        if v is None:
            if strict_mode:
                raise Error("Only base64 data is allowed")
            continue
        if strict_mode and started:
            raise Error("Discontinuous padding not allowed")
        pad = 0
        n += 1
        acc = (acc << 6 | v) & 0xFFFFFF
        bits += 6
        if bits >= 8:
            bits -= 8
            out.append(acc >> bits & 255)
    if n % 4 == 1:
        raise Error(f"Invalid base64-encoded string: number of data characters ({n}) cannot be 1 more than a multiple of 4")
    if n % 4:
        raise Error("Incorrect padding")
    return bytes(out)


def hexlify(data, sep=_none, bytes_per_sep=1):
    data = _viper.buffer(data)
    return (data.hex() if sep is _none else data.hex(sep, bytes_per_sep)).encode()


def unhexlify(s, /):
    s = _ascii(s)
    if len(s) % 2:
        raise Error("Odd-length string")
    r = _accel.unhex(s)
    if r is None:
        raise Error("Non-hexadecimal digit found")
    return r


def b2a_hex(data, sep=_none, bytes_per_sep=1): return hexlify(data, sep, bytes_per_sep)
def a2b_hex(hexstr, /): return unhexlify(hexstr)


def crc32(data, crc=0, /): return _accel.crc32(_viper.buffer(data), _index(crc) & 0xFFFFFFFF)


def crc_hqx(data, crc, /):
    data, crc = _viper.buffer(data), _index(crc) & 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = (crc << 1 ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    return crc


def b2a_qp(data, quotetabs=False, istext=True, header=False):
    data, out, line, i = _viper.buffer(data), bytearray(), 0, 0
    n, nl = len(data), data.find(b"\n")
    end = b"\r\n" if nl > 0 and data[nl - 1] == 13 else b"\n"
    while i < n:
        c, after = data[i], data[i + 1] if i + 1 < n else -1
        if (c > 126 or c == 61 or (header and c == 95) or (c == 46 and line == 0 and after in (-1, 10, 13, 0)) or (not istext and c in (10, 13))
                or (c in (9, 32) and after == -1) or (c < 33 and c not in (10, 13) and (quotetabs or c not in (9, 32)))):
            if line + 3 >= 76:
                out += b"=" + end
                line = 0
            out += b"=%02X" % c
            line += 3
            i += 1
        elif istext and (c == 10 or (c == 13 and after == 10)):
            line = 0
            if out and out[-1] in (9, 32):
                out[-1:] = b"=%02X" % out[-1]
            out += end
            i += 2 if c == 13 else 1
        else:
            if after not in (-1, 10) and line + 1 >= 76:
                out += b"=" + end
                line = 0
            line += 1
            out.append(95 if header and c == 32 else c)
            i += 1
    return bytes(out)


def a2b_qp(data, header=False):
    data, out, i = _ascii(data), bytearray(), 0
    n = len(data)
    while i < n:
        c = data[i]
        i += 1
        if c != 61:
            out.append(32 if header and c == 95 else c)
            continue
        if i >= n:
            break
        c = data[i]
        if c in (10, 13):                          # soft end of line
            i = data.find(b"\n", i) + 1 or n
        elif c == 61:
            out.append(61)
            i += 1
        elif (pair := data[i:i + 2]).isalnum() and len(pair) == 2 and (byte := _accel.unhex(pair)) is not None:
            out += byte
            i += 2
        else:
            out.append(61)
    return bytes(out)


def b2a_uu(data, /, *, backtick=False):
    data = _viper.buffer(data)
    n = len(data)
    if n > 45:
        raise Error("At most 45 bytes at once")
    out = bytearray([32 + n])
    for i in range(0, n, 3):
        a, b, c = (data[i:i + 3] + b"\0\0")[:3]
        out += bytes((32 + (a >> 2), 32 + ((a & 3) << 4 | b >> 4), 32 + ((b & 15) << 2 | c >> 6), 32 + (c & 63)))
    return bytes(out).replace(b" ", b"`") + b"\n" if backtick else bytes(out) + b"\n"


def a2b_uu(data, /):
    data = _ascii(data)
    n = (data[0] - 32 if data else -32) & 63
    out, buf, bits, i = bytearray(), 0, 0, 1
    while len(out) < n:
        c = data[i] if i < len(data) else 10
        if c in b"\r\n":
            c = 0
        elif not 32 <= c <= 96:
            raise Error("Illegal char")
        else:
            c = c - 32 & 63
        i += 1
        buf, bits = buf << 6 | c, bits + 6
        if bits >= 8:
            bits -= 8
            out.append(buf >> bits)
            buf &= (1 << bits) - 1
    if data[i:].strip(b" `\r\n"):
        raise Error("Trailing garbage")
    return bytes(out)
