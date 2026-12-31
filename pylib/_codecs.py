"""What CPython's codecs.py takes from C: the encodings, the search for them, and the error handlers."""
import _viper

_MULTIBYTE = ("big5", "cp932", "cp949", "cp950", "euc_", "gb", "johab", "shift_jis", "hz", "iso2022")
_TRANSFORMS = {"base64": "base64_codec", "base_64": "base64_codec", "bz2": "bz2_codec", "hex": "hex_codec", "quopri": "quopri_codec", "quoted_printable": "quopri_codec",
               "quotedprintable": "quopri_codec", "rot13": "rot_13", "uu": "uu_codec", "zip": "zlib_codec", "zlib": "zlib_codec"}
_search, _cache = [], {}
_multibyte_classes = {}                            # filled by _iso2022
_BOM8, _BOM16, _BOM16B, _BOM32, _BOM32B = b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff", b"\xff\xfe\0\0", b"\0\0\xfe\xff"


# ---------- search ----------
_keys = {}                                         # the last names asked for


def _key(encoding):
    key = _keys.get(encoding)
    if key is None:
        if len(_keys) > 200:
            _keys.clear()
        key = _keys[encoding] = _normal(encoding)
    return key


def _normal(encoding):
    out, gap = [], False
    for c in encoding:
        if c.isascii() and (c.isalnum() or c == "."):
            if gap and out:
                out.append("_")
            out.append(c.lower())
            gap = False
        else:
            gap = True
    return "".join(out)


def _standard(key):
    module = _viper.codec_module(_TRANSFORMS.get(key, key))
    if module is not None:
        return module.getregentry()
    name = "charmap" if key == "charmap" else _MORE.get(key) or _viper.enc_name(key)
    return None if name is None else _make(name)


def lookup(encoding, /):
    if not isinstance(encoding, str):
        raise TypeError(f"lookup() argument must be str, not {type(encoding).__name__}")
    if not encoding.isascii():
        encoding.encode()
    if "\0" in encoding:
        raise ValueError("embedded null character")
    key = _key(encoding)
    if key in _cache:
        return _cache[key]
    for f in (_standard, *_search):
        info = f(key)
        if info is None:
            continue
        if not isinstance(info, tuple) or len(info) != 4:
            raise TypeError("codec search functions must return 4-tuples")
        _cache[key] = info
        return info
    raise LookupError("unknown encoding: " + encoding)


def register(search_function, /):
    if not callable(search_function):
        raise TypeError("argument must be callable")
    _search.append(search_function)


def unregister(search_function, /):
    if search_function in _search:
        _search.remove(search_function)
        _cache.clear()


def _forget_codec(encoding, /):
    _cache.pop(_key(encoding), None)


def _apply(f, obj, errors, what, encoding, kind):
    try:
        r = f(obj, errors)
    except Exception as e:
        e.add_note(f"{what} with '{encoding}' codec failed")
        raise
    if not isinstance(r, tuple) or len(r) != 2:
        raise TypeError(f"{kind} must return a tuple " + ("(object, integer)" if kind == "encoder" else "(object,integer)"))
    return r[0]


def encode(obj, encoding="utf-8", errors="strict"):
    return _apply(lookup(encoding)[0], obj, errors, "encoding", encoding, "encoder")


def decode(obj, encoding="utf-8", errors="strict"):
    return _apply(lookup(encoding)[1], obj, errors, "decoding", encoding, "decoder")


def _text(encoding, obj, errors, back):
    """str.encode and bytes.decode with an encoding that is not built in."""
    info = lookup(encoding)
    if not getattr(info, "_is_text_encoding", True):
        what = "decode" if back else "encode"
        raise LookupError(f"'{encoding}' is not a text encoding; use codecs.{what}() to handle arbitrary codecs")
    r = _apply(info[1] if back else info[0], obj, errors, "decoding" if back else "encoding", encoding, "decoder" if back else "encoder")
    if back and not isinstance(r, str):
        raise TypeError(f"'{encoding}' decoder returned '{type(r).__name__}' instead of 'str'; use codecs.decode() to decode to arbitrary types")
    if not back and not isinstance(r, bytes):
        if isinstance(r, bytearray):
            import warnings
            warnings.warn(f"encoder {encoding} returned bytearray instead of bytes; use codecs.encode() to encode to arbitrary types", RuntimeWarning, stacklevel=3)
            return bytes(r)
        raise TypeError(f"'{encoding}' encoder returned '{type(r).__name__}' instead of 'bytes'; use codecs.encode() to encode to arbitrary types")
    return r


_viper.codec_search(_text)


# ---------- error handlers ----------
def _span(e, *kinds):
    if not isinstance(e, kinds or (UnicodeEncodeError, UnicodeDecodeError, UnicodeTranslateError)):
        raise TypeError(f"don't know how to handle {type(e).__name__} in error callback")
    return e.object[e.start:e.end], e.end


def strict_errors(e):
    if isinstance(e, BaseException):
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


def _surrogatepass(e):
    s, end = _span(e, UnicodeEncodeError, UnicodeDecodeError)
    name = e.encoding.lower().replace("_", "-")
    wide = {"utf-16": 2, "utf-32": 4}.get(name[:6])
    if name not in ("utf-8", "utf8", "cp65001") and not wide or wide and name[6:] not in ("", "-le", "-be"):
        raise e
    order = "big" if name.endswith("-be") else "little"
    if isinstance(s, str):
        if any(not "\ud800" <= c <= "\udfff" for c in s):
            raise e
        if wide:
            return b"".join(ord(c).to_bytes(wide, order) for c in s), end
        return b"".join(bytes((0xE0 | ord(c) >> 12, 0x80 | ord(c) >> 6 & 63, 0x80 | ord(c) & 63)) for c in s), end
    b = e.object[e.start:e.start + (wide or 3)]
    if len(b) == (wide or 3):
        if wide:
            c = int.from_bytes(b, order)
        else:
            c = (b[0] & 15) << 12 | (b[1] & 63) << 6 | b[2] & 63 if b[0] & 0xF0 == 0xE0 and b[1] & 0xC0 == 0x80 and b[2] & 0xC0 == 0x80 else 0
        if 0xD800 <= c <= 0xDFFF:
            return chr(c), e.start + len(b)
    raise e


_errors = {"strict": strict_errors, "ignore": ignore_errors, "replace": replace_errors, "xmlcharrefreplace": xmlcharrefreplace_errors,
           "backslashreplace": backslashreplace_errors, "namereplace": namereplace_errors, "surrogateescape": _surrogateescape, "surrogatepass": _surrogatepass}
_own = dict(_errors)
_viper.add_error("namereplace", namereplace_errors)


def register_error(errors, handler, /):
    if not isinstance(errors, str):
        raise TypeError(f"register_error() argument 1 must be str, not {type(errors).__name__}")
    if not callable(handler):
        raise TypeError("handler must be callable")
    _errors[errors] = handler
    if errors not in _own or errors == "namereplace":
        _viper.add_error(errors, handler)


def _unregister_error(errors, /):
    if errors in _own:
        raise ValueError(f"cannot un-register built-in error handler '{errors}'")
    if errors not in _errors:
        return False
    del _errors[errors]
    _viper.add_error(errors, None)
    return True


def lookup_error(name, /):
    if not isinstance(name, str):
        raise TypeError(f"lookup_error() argument must be str, not {type(name).__name__}")
    if not name.isascii():
        name.encode()
    if "\0" in name:
        raise ValueError("embedded null character")
    if name not in _errors:
        raise LookupError(f"unknown error handler name '{name}'")
    return _errors[name]


def _undecodable(encoding, errors, data, start, end, reason):
    r = lookup_error(errors)(UnicodeDecodeError(encoding, data, start, end, reason))
    if not isinstance(r, tuple) or len(r) != 2 or not isinstance(r[0], str) or not isinstance(r[1], int):
        raise TypeError("decoding error handler must return (str, int) tuple")
    at = r[1] + len(data) if r[1] < 0 else r[1]
    if not 0 <= at <= len(data):
        raise IndexError(f"position {r[1]} from error handler out of bounds")
    return r[0], at


# ---------- the encodings ----------
def _str(s, name):
    if not isinstance(s, str):
        raise TypeError(f"{name}_encode() argument 1 must be str, not {type(s).__name__}")
    return s


def _bytes(b):
    if type(b) is bytes:
        return b
    if isinstance(b, str) or not isinstance(b, (bytes, bytearray, memoryview)) and not hasattr(type(b), "__buffer__"):
        raise TypeError(f"a bytes-like object is required, not '{type(b).__name__}'")
    return memoryview(b).tobytes()


def _tail8(b):
    """How many bytes at the end are the beginning of a character."""
    for k in range(1, min(3, len(b)) + 1):
        c = b[-k]
        if c < 128:
            return 0
        if c >= 0xC0:
            need = 2 if 0xC2 <= c <= 0xDF else 3 if 0xE0 <= c <= 0xEF else 4 if 0xF0 <= c <= 0xF4 else 0
            if k >= need:
                return 0
            if k > 1:
                d = b[1 - k]
                if d < (0xA0 if c == 0xE0 else 0x90 if c == 0xF0 else 0x80) or d > (0x9F if c == 0xED else 0x8F if c == 0xF4 else 0xBF):
                    return 0
            return k
    return 0


def _tail16(b, big):
    odd = len(b) % 2
    n = len(b) - odd
    if n and b[n - 2 if big else n - 1] & 0xFC == 0xD8:
        return odd + 2
    return odd


def _part(name, data, errors, final, keep):
    if keep and not final:
        data = data[:-keep]
    return str(data, name, "strict" if errors is None else errors), len(data)


def utf_8_encode(str, errors=None, /): return _str(str, "utf_8").encode("utf-8", errors or "strict"), len(str)


def utf_8_decode(data, errors=None, final=False, /):
    data = _bytes(data)
    return _part("utf-8", data, errors, final, _tail8(data))


def ascii_encode(str, errors=None, /): return _str(str, "ascii").encode("ascii", errors or "strict"), len(str)
def ascii_decode(data, errors=None, /): return _part("ascii", _bytes(data), errors, True, 0)
def latin_1_encode(str, errors=None, /): return _str(str, "latin_1").encode("latin-1", errors or "strict"), len(str)
def latin_1_decode(data, errors=None, /): return _part("latin-1", _bytes(data), errors, True, 0)


def utf_16_encode(str, errors=None, byteorder=0, /):
    return _str(str, "utf_16").encode("utf-16" if not byteorder else "utf-16-le" if byteorder < 0 else "utf-16-be", errors or "strict"), len(str)


def utf_16_le_encode(str, errors=None, /): return _str(str, "utf_16_le").encode("utf-16-le", errors or "strict"), len(str)
def utf_16_be_encode(str, errors=None, /): return _str(str, "utf_16_be").encode("utf-16-be", errors or "strict"), len(str)


def utf_16_le_decode(data, errors=None, final=False, /):
    data = _bytes(data)
    return _part("utf-16-le", data, errors, final, _tail16(data, False))


def utf_16_be_decode(data, errors=None, final=False, /):
    data = _bytes(data)
    return _part("utf-16-be", data, errors, final, _tail16(data, True))


def utf_16_ex_decode(data, errors=None, byteorder=0, final=False, /):
    data = _bytes(data)
    if not byteorder and len(data) >= 2:
        byteorder = -1 if data[:2] == _BOM16 else 1 if data[:2] == _BOM16B else 0
        return *_part("utf-16", data, errors, final, _tail16(data, byteorder > 0)), byteorder
    s, n = (utf_16_be_decode if byteorder > 0 else utf_16_le_decode)(data, errors, final)
    return s, n, byteorder


def utf_16_decode(data, errors=None, final=False, /): return utf_16_ex_decode(data, errors, 0, final)[:2]


def utf_32_encode(str, errors=None, byteorder=0, /):
    return _str(str, "utf_32").encode("utf-32" if not byteorder else "utf-32-le" if byteorder < 0 else "utf-32-be", errors or "strict"), len(str)


def utf_32_le_encode(str, errors=None, /): return _str(str, "utf_32_le").encode("utf-32-le", errors or "strict"), len(str)
def utf_32_be_encode(str, errors=None, /): return _str(str, "utf_32_be").encode("utf-32-be", errors or "strict"), len(str)


def utf_32_le_decode(data, errors=None, final=False, /):
    data = _bytes(data)
    return _part("utf-32-le", data, errors, final, len(data) % 4)


def utf_32_be_decode(data, errors=None, final=False, /):
    data = _bytes(data)
    return _part("utf-32-be", data, errors, final, len(data) % 4)


def utf_32_ex_decode(data, errors=None, byteorder=0, final=False, /):
    data = _bytes(data)
    if not byteorder and len(data) >= 4:
        byteorder = -1 if data[:4] == _BOM32 else 1 if data[:4] == _BOM32B else 0
        return *_part("utf-32", data, errors, final, len(data) % 4), byteorder
    s, n = (utf_32_be_decode if byteorder > 0 else utf_32_le_decode)(data, errors, final)
    return s, n, byteorder


def utf_32_decode(data, errors=None, final=False, /): return utf_32_ex_decode(data, errors, 0, final)[:2]


def _escape_tail(b, raw):
    p, n = b.find(b"\\"), len(b)
    while p >= 0:
        e = b[p + 1:p + 2]
        if not e:
            return n - p
        size = {b"u": 4, b"U": 8}.get(e, 0 if raw or e != b"x" else 2)
        if size:
            digits = b[p + 2:p + 2 + size]
            if len(digits) < size and all(c in b"0123456789abcdefABCDEF" for c in digits):
                return n - p
        elif e == b"N" and not raw and (p + 2 == n or b[p + 2:p + 3] == b"{" and b.find(b"}", p) < 0):
            return n - p
        p = b.find(b"\\", p + 2)
    return 0


def unicode_escape_encode(str, errors=None, /): return _str(str, "unicode_escape").encode("unicode-escape"), len(str)
def raw_unicode_escape_encode(str, errors=None, /): return _str(str, "raw_unicode_escape").encode("raw-unicode-escape"), len(str)


def unicode_escape_decode(data, errors=None, final=True, /):
    data = data.encode() if isinstance(data, str) else _bytes(data)
    return _part("unicode-escape", data, errors, final, 0 if final else _escape_tail(data, False))


def raw_unicode_escape_decode(data, errors=None, final=True, /):
    data = data.encode() if isinstance(data, str) else _bytes(data)
    return _part("raw-unicode-escape", data, errors, final, 0 if final else _escape_tail(data, True))


def readbuffer_encode(data, errors=None, /):
    data = data.encode() if isinstance(data, str) else _bytes(data)
    return data, len(data)


_B64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_DIRECT = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'(),-./:? \t\r\n!\"#$%&*;<=>@[]^_`{|}")


def utf_7_encode(str, errors=None, /):
    out, shift, bits, buf = bytearray(), False, 0, 0
    for c in _str(str, "utf_7"):
        c = ord(c)
        if c in _DIRECT:
            if shift:
                if bits:
                    out.append(_B64[buf << 6 - bits & 63])
                    bits = buf = 0
                shift = False
                if c in _B64 or c == 45:
                    out.append(45)
            out.append(c)
            continue
        if not shift:
            if c == 43:
                out += b"+-"
                continue
            out.append(43)
            shift = True
        for u in (c,) if c < 0x10000 else (0xD800 + (c - 0x10000 >> 10), 0xDC00 + (c - 0x10000 & 1023)):
            bits += 16
            buf = buf << 16 | u
            while bits >= 6:
                bits -= 6
                out.append(_B64[buf >> bits & 63])
            buf &= (1 << bits) - 1
    if bits:
        out.append(_B64[buf << 6 - bits & 63])
    if shift:
        out.append(45)
    return bytes(out), len(str)


def utf_7_decode(data, errors=None, final=False, /):
    b, errors = _bytes(data), errors or "strict"
    out, p, n, start, mark = [], 0, len(b), 0, 0
    shift, bits, buf, high = False, 0, 0, 0
    while True:
        while p < n:
            c, bad = b[p], None
            if shift:
                v = _B64.find(c)
                if v >= 0:
                    p += 1
                    buf, bits = buf << 6 | v, bits + 6
                    if bits >= 16:
                        bits -= 16
                        u = buf >> bits
                        buf &= (1 << bits) - 1
                        if high:
                            if 0xDC00 <= u < 0xE000:
                                out.append(chr(0x10000 + (high - 0xD800 << 10) + (u - 0xDC00)))
                                high = 0
                                continue
                            out.append(chr(high))
                            high = 0
                        if 0xD800 <= u < 0xDC00:
                            high = u
                        else:
                            out.append(chr(u))
                    continue
                shift = False
                if bits >= 6:
                    p += 1
                    bad = "partial character in base-64 sequence"
                elif bits and buf:
                    p += 1
                    bad = "non-zero padding bits in base-64 sequence"
                else:
                    if high and c < 128 and c in _DIRECT:
                        out.append(chr(high))
                    high = 0
                    if c == 45:
                        p += 1
                    continue
            elif c == 43:
                start = p
                p += 1
                if b[p:p + 1] == b"-":
                    p += 1
                    out.append("+")
                    continue
                if p < n and b[p] not in _B64:
                    p += 1
                    bad = "ill-formed sequence"
                else:
                    shift, high, mark, bits, buf = True, 0, len(out), 0, 0
                    continue
            elif c < 128:
                p += 1
                out.append(chr(c))
                continue
            else:
                start = p
                p += 1
                bad = "unexpected special character"
            r, p = _undecodable("utf7", errors, b, start, p, bad)
            out.append(r)
        if shift and final and (high or bits >= 6 or bits and buf):
            r, p = _undecodable("utf7", errors, b, start, n, "unterminated shift sequence")
            out.append(r)
            shift = False
            if p < n:
                continue
        break
    if shift and not final:
        return "".join(out[:mark]), start
    return "".join(out), p


def charmap_build(map, /): return {ord(c): i for i, c in enumerate(map) if i < 256 and c != "\ufffe"}


def charmap_encode(str, errors=None, mapping=None, /):
    if mapping is None:
        return latin_1_encode(str, errors)
    s, errors, out, i, n = _str(str, "charmap"), errors or "strict", bytearray(), 0, len(str)

    def put(c):
        try:
            x = mapping[ord(c)]
        except LookupError:
            return False
        if x is None:
            return False
        if isinstance(x, int):
            if not 0 <= x < 256:
                raise TypeError("character mapping must be in range(256)")
            out.append(x)
        elif isinstance(x, bytes):
            out.extend(x)
        else:
            raise TypeError(f"character mapping must return integer, bytes or None, not {type(x).__name__}")
        return True

    while i < n:
        if put(s[i]):
            i += 1
            continue
        j, size = i + 1, len(out)
        while j < n and not put(s[j]):
            j += 1
        del out[size:]
        e = UnicodeEncodeError("charmap", s, i, j, "character maps to <undefined>")
        r = lookup_error(errors)(e)
        if not isinstance(r, tuple) or len(r) != 2 or not isinstance(r[0], (str_, bytes)) or not isinstance(r[1], int):
            raise TypeError("encoding error handler must return (str/bytes, int) tuple")
        if isinstance(r[0], bytes):
            out += r[0]
        else:
            for c in r[0]:
                if not put(c):
                    raise e
        i = r[1] + n if r[1] < 0 else r[1]
        if not 0 <= i <= n:
            raise IndexError(f"position {r[1]} from error handler out of bounds")
    return bytes(out), n


def charmap_decode(data, errors=None, mapping=None, /):
    if mapping is None:
        return latin_1_decode(data, errors)
    b, errors, out, i = _bytes(data), errors or "strict", [], 0
    while i < len(b):
        try:
            x = mapping[b[i]]
        except LookupError:
            x = None
        if isinstance(x, int):
            if not 0 <= x < 0x110000:
                raise TypeError("character mapping must be in range(0x110000)")
            x = None if x == 0xFFFE else chr(x)
        elif x is not None and not isinstance(x, str_):
            raise TypeError("character mapping must return integer, None or str")
        if x is None or x == "\ufffe":
            x, i = _undecodable("charmap", errors, b, i, i + 1, "character maps to <undefined>")
        else:
            i += 1
        out.append(x)
    return "".join(out), len(b)


str_ = str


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
    if not isinstance(data, bytes):
        raise TypeError(f"escape_encode() argument 1 must be bytes, not {type(data).__name__}")
    r = repr(bytes(data))[2:-1]
    return (r.replace("'", "\\'") if b'"' not in data or b"'" not in data else r).encode(), len(data)


if _viper.code_pages():
    def code_page_encode(code_page, str, errors=None, /):
        _str(str, "code_page")
        if code_page < 0:
            raise ValueError("invalid code page number")
        name = "mbcs" if code_page == 0 else "oem" if code_page == 1 else "CP_UTF8" if code_page == 65001 else f"cp{code_page}"
        if code_page == 65001:
            out = str.encode("utf-8", "surrogatepass" if errors == "surrogatepass" else "strict") if errors in (None, "strict", "surrogatepass") and not any("\ud800" <= c <= "\udfff" for c in str) else None
            if out is not None:
                return out, len(str)
        out = _viper.code_page_encode(code_page, str)
        if out is not None:
            return out, len(str)
        errors, parts, i, n = errors or "strict", [], 0, len(str)
        while i < n:
            c = _viper.code_page_encode(code_page, str[i])
            if c is not None:
                parts.append(c)
                i += 1
                continue
            if errors == "replace":
                parts.append(b"?")
                i += 1
                continue
            e = UnicodeEncodeError(name, str, i, i + 1, "invalid character")
            r, i = lookup_error(errors)(e)
            if isinstance(r, str_):
                q = _viper.code_page_encode(code_page, r)
                if q is None:
                    raise e
                r = q
            parts.append(r)
        return b"".join(parts), n

    def code_page_decode(code_page, data, errors=None, final=False, /):
        data = _bytes(data)
        if code_page < 0:
            raise ValueError("invalid code page number")
        if not data:
            return "", 0
        name = "mbcs" if code_page == 0 else "oem" if code_page == 1 else "CP_UTF8" if code_page == 65001 else f"cp{code_page}"
        size = len(data)
        if not final and _viper.code_page_lead(code_page, data):
            size -= 1
            data = data[:size]
        out = _viper.code_page_decode(code_page, data)
        if out is not None:
            return out, size
        errors, parts, i = errors or "strict", [], 0
        while i < size:
            for k in range(1, 5):
                c = _viper.code_page_decode(code_page, data[i:i + k]) if i + k <= size else None
                if c is not None:
                    parts.append(c)
                    i += k
                    break
            else:
                r, i = _undecodable(name, errors, data, i, i + 1, "No mapping for the Unicode character exists in the target code page.")
                parts.append(r)
        return "".join(parts), size

    def mbcs_encode(str, errors=None, /): return code_page_encode(0, _str(str, "mbcs"), errors)
    def mbcs_decode(data, errors=None, final=False, /): return code_page_decode(0, data, errors, final)
    def oem_encode(str, errors=None, /): return code_page_encode(1, _str(str, "oem"), errors)
    def oem_decode(data, errors=None, final=False, /): return code_page_decode(1, data, errors, final)


# ---------- CodecInfo of the built-in encodings ----------
_STATEFUL = {"utf-8": (utf_8_encode, utf_8_decode), "utf-16-le": (utf_16_le_encode, utf_16_le_decode), "utf-16-be": (utf_16_be_encode, utf_16_be_decode),
             "utf-32-le": (utf_32_le_encode, utf_32_le_decode), "utf-32-be": (utf_32_be_encode, utf_32_be_decode), "utf-7": (utf_7_encode, utf_7_decode),
             "unicode-escape": (unicode_escape_encode, unicode_escape_decode), "raw-unicode-escape": (raw_unicode_escape_encode, raw_unicode_escape_decode)}

_MORE = {"utf_7": "utf-7", "utf7": "utf-7", "u7": "utf-7", "unicode_1_1_utf_7": "utf-7"}
if _viper.code_pages():
    _STATEFUL["mbcs"], _STATEFUL["oem"] = (mbcs_encode, mbcs_decode), (oem_encode, oem_decode)
    _MORE.update(mbcs="mbcs", ansi="mbcs", dbcs="mbcs", oem="oem")


def _again(name, kind, errors):
    """What a pickled incremental encoder or decoder is made of."""
    return getattr(_make(name), kind)(errors)


def _make(name):
    """The CodecInfo, whose incremental classes can be pickled and copied although no name leads to them."""
    info = _made(name)
    for kind in ("incrementalencoder", "incrementaldecoder"):
        def reduce(self, protocol=2, *, kind=kind):
            return _again, (name, kind, self.errors), self.__dict__.copy()
        getattr(info, kind).__reduce_ex__ = reduce
    return info


def _made(name):
    import codecs
    if name == "charmap":                          # Latin-1, unless a mapping is given
        class IncrementalEncoder(codecs.IncrementalEncoder):
            def __init__(self, errors="strict", mapping=None):
                super().__init__(errors)
                self.mapping = mapping

            def encode(self, input, final=False): return charmap_encode(input, self.errors, self.mapping)[0]

        class IncrementalDecoder(codecs.IncrementalDecoder):
            def __init__(self, errors="strict", mapping=None):
                super().__init__(errors)
                self.mapping = mapping

            def decode(self, input, final=False): return charmap_decode(input, self.errors, self.mapping)[0]

        class StreamWriter(codecs.StreamWriter):
            def __init__(self, stream, errors="strict", mapping=None):
                super().__init__(stream, errors)
                self.mapping = mapping

            def encode(self, input, errors="strict"): return charmap_encode(input, errors, self.mapping)

        class StreamReader(codecs.StreamReader):
            def __init__(self, stream, errors="strict", mapping=None):
                super().__init__(stream, errors)
                self.mapping = mapping

            def decode(self, input, errors="strict"): return charmap_decode(input, errors, self.mapping)

        return codecs.CodecInfo(charmap_encode, charmap_decode, StreamReader, StreamWriter, IncrementalEncoder, IncrementalDecoder, name)
    if name in _STATEFUL:
        enc, dec = _STATEFUL[name]

        class IncrementalEncoder(codecs.IncrementalEncoder):
            def encode(self, input, final=False): return enc(input, self.errors)[0]

        class IncrementalDecoder(codecs.BufferedIncrementalDecoder):
            def _buffer_decode(self, input, errors, final): return dec(input, errors, final)

        class StreamWriter(codecs.StreamWriter):
            def encode(self, input, errors="strict"): return enc(input, errors)

        class StreamReader(codecs.StreamReader):
            def decode(self, input, errors="strict"): return dec(input, errors, False)

        def decode(input, errors="strict"): return dec(input, errors, True)
        return codecs.CodecInfo(enc, decode, StreamReader, StreamWriter, IncrementalEncoder, IncrementalDecoder, name)

    def encode(input, errors="strict"): return input.encode(name, errors), len(input)
    def decode(input, errors="strict"): return str(_bytes(input), name, errors), len(input)
    if name in _multibyte_classes:
        E, D = _multibyte_classes[name]()
        D = type("IncrementalDecoder", (D, MultibyteIncrementalDecoder), {})
    elif name in ("utf-16", "utf-32", "utf-8-sig") or name.startswith(_MULTIBYTE):
        enc, dec = _keepers()
        E = type("IncrementalEncoder", (enc,), {"_name": name})
        D = type("IncrementalDecoder", (dec, MultibyteIncrementalDecoder) if name[:3] != "utf" else (dec,), {"_name": name})
    else:
        class E(codecs.IncrementalEncoder):
            def encode(self, input, final=False): return input.encode(name, self.errors)

        class D(codecs.IncrementalDecoder):
            def decode(self, input, final=False): return str(_bytes(input), name, self.errors)
        E.__name__, D.__name__ = "IncrementalEncoder", "IncrementalDecoder"

    class Writer(codecs.StreamWriter):
        def encode(self, input, errors="strict"):
            if name[:3] != "utf":
                return input.encode(name, errors), len(input)
            if self._first is None:             # the mark is written once
                self._first = E(errors)
            return self._first.encode(input), len(input)

        def reset(self): self._first = None
        _first = None

    class Reader(codecs.StreamReader):
        def decode(self, input, errors="strict"):
            d = D(errors)
            r = d.decode(input)
            return r, len(input) - len(d.getstate()[0])
    Writer.__name__, Reader.__name__ = "StreamWriter", "StreamReader"
    return codecs.CodecInfo(encode, decode, Reader, Writer, E, D, name)


class MultibyteIncrementalDecoder: pass


_kept = []


def _keepers():
    """The incremental classes of the encodings that write a mark first or have characters of several bytes."""
    if _kept:
        return _kept
    import codecs

    class _TextEncoder(codecs.IncrementalEncoder):
        _started = False

        def encode(self, input, final=False):
            r = input.encode(self._name, self.errors)
            bom = {"utf-16": 2, "utf-32": 4, "utf-8-sig": 3}.get(self._name, 0)
            if self._started:           # the byte order mark is written once
                r = r[bom:]
            self._started = self._started or bool(input)
            return r

        def reset(self): self._started = False
        def getstate(self): return 0 if self._started or self._name[:3] != "utf" else 1 if self._name == "utf-8-sig" else 2
        def setstate(self, state): self._started = not state


    class _Decode(codecs.IncrementalDecoder):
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
                big = data[:w] == (_BOM16B if w == 2 else _BOM32B)
                data = data[w:] if big or data[:w] == (_BOM16 if w == 2 else _BOM32) else data
                self._order = name + ("-be" if big else "-le")
            if name == "utf-8-sig" and self._order is None:
                if not final and len(data) < 3 and _BOM8.startswith(data):
                    self.buffer = data
                    return ""
                data = data[3:] if data.startswith(_BOM8) else data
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

        def __init__(self, errors="strict"): self.errors, self.buffer = errors, b""

        def getstate(self):
            return self.buffer, (1 if self._name == "utf-8-sig" else 2 if self._name[:3] == "utf" else 0) if self._order is None else 1 if self._order.endswith("-be") else 0

        def setstate(self, state):
            self.buffer, flag = state
            if self._name == "utf-8-sig":
                self._order = None if flag else "utf-8"
            elif self._name[:3] == "utf":
                self._order = {0: self._name + "-le", 1: self._name + "-be"}.get(flag)

    _kept.extend((_TextEncoder, _Decode))
    return _kept
