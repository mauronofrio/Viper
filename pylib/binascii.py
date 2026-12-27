class Error(ValueError):
    pass


class Incomplete(Exception):
    pass


_B64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_REV = {c: i for i, c in enumerate(_B64)}


def b2a_base64(data, *, newline=True):
    data = bytes(data)
    out = bytearray()
    for i in range(0, len(data) - 2, 3):
        n = data[i] << 16 | data[i + 1] << 8 | data[i + 2]
        out.append(_B64[n >> 18])
        out.append(_B64[n >> 12 & 63])
        out.append(_B64[n >> 6 & 63])
        out.append(_B64[n & 63])
    r = len(data) % 3
    if r == 1:
        n = data[-1] << 4
        out += bytes([_B64[n >> 6], _B64[n & 63], 61, 61])
    elif r == 2:
        n = (data[-2] << 8 | data[-1]) << 2
        out += bytes([_B64[n >> 12], _B64[n >> 6 & 63], _B64[n & 63], 61])
    if newline:
        out.append(10)
    return bytes(out)


def a2b_base64(s, *, strict_mode=False):
    if isinstance(s, str):
        s = s.encode("ascii")
    out, acc, bits, n, pad = bytearray(), 0, 0, 0, 0
    for c in s:
        if c == 61:
            pad += 1
            if n % 4 >= 2 and n % 4 + pad >= 4:
                break
            continue
        v = _REV.get(c)
        if v is None:
            if strict_mode:
                raise Error("Only base64 data is allowed")
            continue
        pad = 0
        n += 1
        acc = (acc << 6 | v) & 0xFFFFFF
        bits += 6
        if bits >= 8:
            bits -= 8
            out.append(acc >> bits & 255)
    if n % 4 == 1:
        raise Error(f"Invalid base64-encoded string: number of data characters ({n}) cannot be 1 more than a multiple of 4")
    if n % 4 and n % 4 + pad < 4:
        raise Error("Incorrect padding")
    return bytes(out)


def hexlify(data, sep=None, bytes_per_sep=1):
    return bytes(data).hex().encode()


def unhexlify(s):
    if isinstance(s, str):
        s = s.encode("ascii")
    if len(s) % 2:
        raise Error("Odd-length string")
    try:
        return bytes([int(s[i:i + 2].decode(), 16) for i in range(0, len(s), 2)])
    except ValueError:
        raise Error("Non-hexadecimal digit found") from None


b2a_hex, a2b_hex = hexlify, unhexlify
_T = []


def crc32(data, crc=0):
    if not _T:
        for i in range(256):
            for _ in range(8):
                i = i >> 1 ^ (0xEDB88320 if i & 1 else 0)
            _T.append(i)
    crc ^= 0xFFFFFFFF
    for b in data:
        crc = _T[(crc ^ b) & 255] ^ crc >> 8
    return crc ^ 0xFFFFFFFF
