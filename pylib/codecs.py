BOM_UTF8 = b"\xef\xbb\xbf"
BOM_LE = BOM_UTF16_LE = BOM = BOM_UTF16 = b"\xff\xfe"
BOM_BE = BOM_UTF16_BE = b"\xfe\xff"
BOM_UTF32_LE = BOM_UTF32 = b"\xff\xfe\x00\x00"
BOM_UTF32_BE = b"\x00\x00\xfe\xff"


def encode(obj, encoding="utf-8", errors="strict"):
    if encoding in ("hex", "hex_codec"):
        return bytes(obj).hex().encode()
    if encoding in ("base64", "base64_codec"):
        import base64
        return base64.encodebytes(obj)
    return obj.encode(encoding, errors)


def decode(obj, encoding="utf-8", errors="strict"):
    if encoding in ("hex", "hex_codec"):
        return bytes.fromhex(bytes(obj).decode())
    if encoding in ("base64", "base64_codec"):
        import base64
        return base64.decodebytes(obj)
    return obj.decode(encoding, errors)


class CodecInfo:
    def __init__(self, name):
        self.name = name
        self.encode = lambda s, errors="strict": (s.encode(name, errors), len(s))
        self.decode = lambda b, errors="strict": (bytes(b).decode(name, errors), len(b))
        self.incrementaldecoder = lambda errors="strict": IncrementalDecoder(name, errors)
        self.incrementalencoder = lambda errors="strict": IncrementalEncoder(name, errors)


def lookup(encoding):
    n = encoding.lower().replace("_", "-")
    n = {"utf8": "utf-8", "latin-1": "iso8859-1", "latin1": "iso8859-1", "iso-8859-1": "iso8859-1", "us-ascii": "ascii"}.get(n, n)
    try:
        "".encode(n)
    except LookupError:
        raise LookupError("unknown encoding: " + encoding) from None
    return CodecInfo(n)


def getencoder(encoding): return lookup(encoding).encode
def getdecoder(encoding): return lookup(encoding).decode


class IncrementalEncoder:
    def __init__(self, name, errors="strict"): self._n, self.errors = name, errors
    def encode(self, s, final=False): return s.encode(self._n, self.errors)
    def reset(self): pass


class IncrementalDecoder:
    def __init__(self, name, errors="strict"): self._n, self.errors, self._b = name, errors, b""

    def decode(self, data, final=False):
        data, cut = self._b + bytes(data), 0
        if self._n == "utf-8" and not final:     # keep an incomplete trailing sequence for the next call
            for k in range(1, min(4, len(data) + 1)):
                c = data[-k]
                if c >= 0xC0:
                    if k < (2 if c < 0xE0 else 3 if c < 0xF0 else 4):
                        cut = k
                    break
                if c < 0x80:
                    break
        end = len(data) - cut
        self._b = data[end:]
        return data[:end].decode(self._n, self.errors)

    def reset(self): self._b = b""


def getincrementaldecoder(encoding):
    n = lookup(encoding).name
    return lambda errors="strict": IncrementalDecoder(n, errors)


def getincrementalencoder(encoding):
    n = lookup(encoding).name
    return lambda errors="strict": IncrementalEncoder(n, errors)


_open = open


def open(filename, mode="r", encoding=None, errors="strict", buffering=-1):
    return _open(filename, mode, encoding=encoding or "utf-8")
