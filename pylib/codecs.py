import _viper

BOM_UTF8 = b"\xef\xbb\xbf"
BOM_LE = BOM_UTF16_LE = BOM = BOM_UTF16 = b"\xff\xfe"
BOM_BE = BOM_UTF16_BE = b"\xfe\xff"
BOM_UTF32_LE = BOM_UTF32 = b"\xff\xfe\x00\x00"
BOM_UTF32_BE = b"\x00\x00\xfe\xff"
_MULTIBYTE = ("big5", "cp932", "cp949", "cp950", "euc_", "gb", "johab", "shift_jis", "hz", "iso2022")
_search = []


def _bytes_codec(encoding):
    n = encoding.lower().replace("-", "_")
    return n[:-6] if n.endswith("_codec") else n


def encode(obj, encoding="utf-8", errors="strict"):
    n = _bytes_codec(encoding)
    if n == "hex":
        return bytes(obj).hex().encode()
    if n in ("base64", "base_64"):
        import base64
        return base64.encodebytes(obj)
    if n in ("rot13", "rot_13"):
        return "".join(_rot13(c) for c in obj)
    if isinstance(obj, str):
        return obj.encode(encoding, errors)
    return lookup(encoding).encode(obj, errors)[0]


def decode(obj, encoding="utf-8", errors="strict"):
    n = _bytes_codec(encoding)
    if n == "hex":
        return bytes.fromhex(bytes(obj).decode())
    if n in ("base64", "base_64"):
        import base64
        return base64.decodebytes(obj)
    if n in ("rot13", "rot_13"):
        return "".join(_rot13(c) for c in obj)
    if n in ("unicode_escape", "raw_unicode_escape") and isinstance(obj, str):
        obj = obj.encode()
    return str(obj, encoding, errors)


def escape_decode(data, errors="strict", /):
    """Bytes with the escapes of a bytes literal."""
    if isinstance(data, str):
        data = data.encode()
    out, i, n = bytearray(), 0, len(data)
    while i < n:
        c = data[i]
        i += 1
        if c != 92:
            out.append(c)
            continue
        if i >= n:
            raise ValueError("Trailing \\ in string")
        c = chr(data[i])
        i += 1
        if c in "01234567":
            j = i
            while j < n and j < i + 2 and 48 <= data[j] <= 55:
                j += 1
            out.append(int(data[i - 1:j], 8) & 255)
            i = j
        elif c == "x":
            h = data[i:i + 2]
            if len(h) == 2 and all(chr(d) in "0123456789abcdefABCDEF" for d in h):
                out.append(int(h, 16))
                i += 2
            elif errors == "strict":
                raise ValueError(f"invalid \\x escape at position {i - 2}")
            else:
                if errors == "replace":
                    out.append(63)
                elif errors != "ignore":
                    raise ValueError(f"decoding error; unknown error handling code: {errors}")
                if h[:1] and chr(h[0]) in "0123456789abcdefABCDEF":
                    i += 1
        elif c != "\n":
            k = "\\'\"abfnrtv".find(c)
            out += b"\\'\"\a\b\f\n\r\t\v"[k:k + 1] if k >= 0 else b"\\" + bytes([ord(c)])
    return bytes(out), n


def escape_encode(data, errors="strict", /):
    r = repr(bytes(data))[2:-1]
    return (r.replace("'", "\\'") if b'"' not in data or b"'" not in data else r).encode(), len(data)


def _rot13(c):
    base = 97 if "a" <= c <= "z" else 65 if "A" <= c <= "Z" else 0
    return chr((ord(c) - base + 13) % 26 + base) if base else c


class Codec:
    def encode(self, input, errors="strict"): raise NotImplementedError
    def decode(self, input, errors="strict"): raise NotImplementedError


class CodecInfo(tuple):
    def __new__(cls, encode, decode, streamreader=None, streamwriter=None, incrementalencoder=None,
                incrementaldecoder=None, name=None, *, _is_text_encoding=None):
        self = tuple.__new__(cls, (encode, decode, streamreader, streamwriter))
        self.name, self.encode, self.decode = name, encode, decode
        self.incrementalencoder, self.incrementaldecoder = incrementalencoder, incrementaldecoder
        self.streamreader, self.streamwriter = streamreader, streamwriter
        return self

    def __repr__(self):
        return f"<codecs.CodecInfo object for encoding {self.name}>"


class IncrementalEncoder:
    def __init__(self, errors="strict"): self.errors, self.buffer = errors, ""
    def encode(self, input, final=False): raise NotImplementedError
    def reset(self): self.buffer = ""
    def getstate(self): return self.buffer or 0
    def setstate(self, state): self.buffer = state or ""


class BufferedIncrementalEncoder(IncrementalEncoder):
    def _buffer_encode(self, input, errors, final): raise NotImplementedError

    def encode(self, input, final=False):
        data = self.buffer + input
        result, consumed = self._buffer_encode(data, self.errors, final)
        self.buffer = data[consumed:]
        return result


class IncrementalDecoder:
    def __init__(self, errors="strict"): self.errors, self.buffer = errors, b""
    def decode(self, input, final=False): raise NotImplementedError
    def reset(self): self.buffer = b""
    def getstate(self): return (self.buffer, 0)
    def setstate(self, state): self.buffer = state[0]


class BufferedIncrementalDecoder(IncrementalDecoder):
    def _buffer_decode(self, input, errors, final): raise NotImplementedError

    def decode(self, input, final=False):
        data = self.buffer + bytes(input)
        result, consumed = self._buffer_decode(data, self.errors, final)
        self.buffer = data[consumed:]
        return result


class MultibyteIncrementalDecoder(IncrementalDecoder): pass


class _TextEncoder(IncrementalEncoder):
    _started = False

    def encode(self, input, final=False):
        r = input.encode(self._name, self.errors)
        bom = {"utf-16": 2, "utf-32": 4, "utf-8-sig": 3}.get(self._name, 0)
        if self._started:           # the byte order mark is written once
            r = r[bom:]
        self._started = self._started or bool(input)
        return r

    def reset(self): self._started = False


class _Decode:
    """Decodes what is complete and keeps an unfinished trailing sequence for the next call."""
    _order = None

    def decode(self, input, final=False):
        data, name = self.buffer + bytes(input), self._name
        self.buffer = b""
        if name in ("utf-16", "utf-32") and self._order is None:
            w = 2 if name == "utf-16" else 4
            if len(data) < w and not final:
                self.buffer = data
                return ""
            big = data[:w] == (BOM_UTF16_BE if w == 2 else BOM_UTF32_BE)
            data = data[w:] if big or data[:w] == (BOM_UTF16_LE if w == 2 else BOM_UTF32_LE) else data
            self._order = name + ("-be" if big else "-le")
        if name == "utf-8-sig" and self._order is None:
            if not final and len(data) < 3 and BOM_UTF8.startswith(data):
                self.buffer = data
                return ""
            data = data[3:] if data.startswith(BOM_UTF8) else data
            self._order = "utf-8"
        name = self._order or name
        try:
            return data.decode(name, "strict")
        except UnicodeDecodeError as e:
            if not final and e.end == len(data) and e.reason in ("unexpected end of data", "truncated data", "incomplete multibyte sequence"):
                self.buffer = data[e.start:]
                return data[:e.start].decode(name, self.errors)
            if self.errors == "strict":
                raise
        # earlier errors are handled by the caller's policy: look for an unfinished tail separately
        for k in range(1, 4) if not final else ():
            try:
                data[-k:].decode(name)
            except UnicodeDecodeError as e:
                if e.start == 0 and e.end == k and e.reason in ("unexpected end of data", "truncated data", "incomplete multibyte sequence"):
                    self.buffer = data[-k:]
                    return data[:-k].decode(name, self.errors)
        return data.decode(name, self.errors)

    def reset(self): self.buffer, self._order = b"", None


class StreamWriter(Codec):
    def __init__(self, stream, errors="strict"): self.stream, self.errors = stream, errors
    def write(self, object): self.stream.write(self.encode(object, self.errors)[0])

    def writelines(self, lines): self.write("".join(lines))
    def reset(self): pass
    def __getattr__(self, name): return getattr(self.stream, name)
    def __enter__(self): return self
    def __exit__(self, *a): self.stream.close()


class StreamReader(Codec):
    def __init__(self, stream, errors="strict"): self.stream, self.errors, self._text = stream, errors, None

    def _load(self):
        if self._text is None:
            import io
            self._text = io.StringIO(self.decode(self.stream.read(), self.errors)[0])
        return self._text

    def read(self, size=-1, chars=-1, firstline=False): return self._load().read(max(size, chars))
    def readline(self, size=None, keepends=True): return self._load().readline()
    def readlines(self, sizehint=None, keepends=True): return list(self._load())
    def __iter__(self): return iter(self._load())
    def reset(self): pass
    def __getattr__(self, name): return getattr(self.stream, name)
    def __enter__(self): return self
    def __exit__(self, *a): self.stream.close()


_cache = {}


def _make(name):
    def encode(s, errors="strict"): return s.encode(name, errors), len(s)
    def decode(b, errors="strict"): return bytes(b).decode(name, errors), len(b)
    multi = name.startswith(_MULTIBYTE)
    dec = type("IncrementalDecoder", (_Decode, MultibyteIncrementalDecoder if multi else IncrementalDecoder), {"_name": name})
    enc = type("IncrementalEncoder", (_TextEncoder,), {"_name": name})

    class Writer(StreamWriter):
        def encode(self, s, errors="strict"): return s.encode(name, errors), len(s)

    class Reader(StreamReader):
        def decode(self, b, errors="strict"): return bytes(b).decode(name, errors), len(b)
    Writer.__name__, Reader.__name__ = "StreamWriter", "StreamReader"
    return CodecInfo(encode, decode, Reader, Writer, enc, dec, name)


def lookup(encoding):
    if encoding in _cache:
        return _cache[encoding]
    for f in _search:
        info = f(encoding.lower().replace(" ", "_").replace("-", "_"))
        if info is not None:
            return info
    n = _viper.enc_name(encoding)
    if n is None:
        raise LookupError("unknown encoding: " + encoding)
    r = _cache[encoding] = _make(n)
    return r


def register(search_function): _search.append(search_function)
def unregister(search_function): _search.remove(search_function)
def getencoder(encoding): return lookup(encoding).encode
def getdecoder(encoding): return lookup(encoding).decode
def getincrementalencoder(encoding): return lookup(encoding).incrementalencoder
def getincrementaldecoder(encoding): return lookup(encoding).incrementaldecoder
def getreader(encoding): return lookup(encoding).streamreader
def getwriter(encoding): return lookup(encoding).streamwriter


def _span(e, *kinds):
    if not isinstance(e, kinds or (UnicodeEncodeError, UnicodeDecodeError, UnicodeTranslateError)):
        raise TypeError(f"don't know how to handle {type(e).__name__} in error callback")
    return e.object[e.start:e.end], e.end


def strict_errors(e):
    if isinstance(e, Exception):
        raise e
    raise TypeError("codec must pass exception instance")


def ignore_errors(e): return "", _span(e)[1]


def replace_errors(e):
    s, end = _span(e)
    return "\ufffd" if isinstance(e, UnicodeDecodeError) else ("?" if isinstance(e, UnicodeEncodeError) else "\ufffd") * len(s), end


def xmlcharrefreplace_errors(e):
    s, end = _span(e, UnicodeEncodeError)
    return "".join(f"&#{ord(c)};" for c in s), end


def backslashreplace_errors(e):
    s, end = _span(e)
    n = [ord(c) for c in s] if isinstance(s, str) else s
    return "".join(f"\\x{c:02x}" if c < 256 else f"\\u{c:04x}" if c < 65536 else f"\\U{c:08x}" for c in n), end


def namereplace_errors(e):
    import unicodedata
    s, end = _span(e, UnicodeEncodeError)
    return "".join(f"\\N{{{unicodedata.name(c)}}}" if unicodedata.name(c, "") else backslashreplace_errors(UnicodeEncodeError("", c, 0, 1, ""))[0] for c in s), end


def _surrogateescape(e):
    s, end = _span(e, UnicodeEncodeError, UnicodeDecodeError)
    if isinstance(s, str):
        if all("\udc80" <= c <= "\udcff" for c in s):
            return bytes(ord(c) - 0xDC00 for c in s), end
    elif all(c >= 128 for c in s):
        return "".join(chr(0xDC00 + c) for c in s), end
    raise e


_errors = {"strict": strict_errors, "ignore": ignore_errors, "replace": replace_errors, "xmlcharrefreplace": xmlcharrefreplace_errors,
           "backslashreplace": backslashreplace_errors, "namereplace": namereplace_errors, "surrogateescape": _surrogateescape}
_viper.add_error("namereplace", namereplace_errors)


def register_error(name, handler):
    if not callable(handler):
        raise TypeError("handler must be callable")
    _errors[name] = handler
    _viper.add_error(name, handler)


def lookup_error(name):
    if name not in _errors:
        raise LookupError(f"unknown error handler name '{name}'")
    return _errors[name]


def iterdecode(iterator, encoding, errors="strict", **kwargs):
    d = getincrementaldecoder(encoding)(errors)
    for x in iterator:
        out = d.decode(x)
        if out:
            yield out
    out = d.decode(b"", True)
    if out:
        yield out


def iterencode(iterator, encoding, errors="strict", **kwargs):
    e = getincrementalencoder(encoding)(errors)
    for x in iterator:
        out = e.encode(x)
        if out:
            yield out


_open = open


def open(filename, mode="r", encoding=None, errors="strict", buffering=-1):
    if encoding is None:
        return _open(filename, mode)
    if "b" not in mode:
        mode += "b"
    f, info = _open(filename, mode), lookup(encoding)
    return (info.streamreader if "r" in mode else info.streamwriter)(f, errors)
