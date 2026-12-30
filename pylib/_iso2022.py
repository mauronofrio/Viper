"""The encodings that change character set along the way: ISO-2022-JP and its relatives, ISO-2022-KR and HZ.

The characters come from the tables of the EUC encodings, which have the same sets. The compiler adds this module to
programs that name one of these encodings.
"""
import _cjk
import _codecs
import _viper
import codecs

_WIDE = 0x80                                       # added to the mark of a set whose characters take two bytes
_ASCII, _LATIN1, _GREEK, _KANA, _ROMAN = 0x42, 0x41, 0x46, 0x49, 0x4A
_GB, _JIS, _KS, _JIS2, _OLD, _X1, _X2, _Y1 = 0xC1, 0xC2, 0xC3, 0xC4, 0xC0, 0xCF, 0xD0, 0xD1
_GREEK_GAPS = {0xA4, 0xA5, 0xAA, 0xAE, 0xD2, 0xFF}
_CELLS = [(a, b) for a in range(0x21, 0x7F) for b in range(0x21, 0x7F)]
_tables = {}


def _lookup(name): return codecs.lookup_error(name)


def _table(mark):
    """(bytes -> text, text -> bytes) of a set."""
    if mark == _OLD:
        return _table(_JIS)
    if mark not in _tables:
        key, lead = {_GB: ("gb2312", b""), _JIS: ("eucjp", b""), _KS: ("euckr", b""), _JIS2: ("eucjp", b"\x8f"), _X1: ("eucjisx0213", b""),
                     _X2: ("eucjisx0213", b"\x8f"), _Y1: ("eucjis2004", b"")}[mark]
        to = {}
        for a, b in _CELLS:
            if mark == _X2 and (a in (0x22, 0x26, 0x27, 0x29, 0x2A, 0x2B) or 0x30 <= a < 0x6E):      # there EUC has JIS X 0212
                continue
            t = _cjk.decode(key, key, lead + bytes((a | 0x80, b | 0x80)), "replace", _lookup)
            if "\ufffd" not in t:
                to[bytes((a, b))] = t
        to.update({_KS: {b"$T": "\u3164"}, _X1: {b'"2': "~"}, _Y1: {b'"2': "~"}, _X2: {b"};": "\u9b1c"}}.get(mark, {}))      # not as in EUC
        _tables[mark] = to, {t: b for b, t in reversed(to.items())}
        if mark == _X2:
            _tables[mark][1]["\u9b1d"] = b"};"
    return _tables[mark]


def _decode_one(mark, data):
    if mark == _ROMAN:
        return {0x5C: "\xa5", 0x7E: "\u203e"}.get(data[0], chr(data[0]))
    if mark == _KANA:
        return chr(data[0] + 0xFF40) if 0x21 <= data[0] <= 0x5F else None
    return _table(mark)[0].get(data)


def _encode_one(mark, c):
    if mark == _ROMAN:
        return {"\xa5": b"\\", "\u203e": b"~"}.get(c)
    if mark == _KANA:
        return bytes((ord(c) - 0xFF40,)) if "\uff61" <= c <= "\uff9f" else None
    if mark in (_LATIN1, _GREEK):
        return None
    return _table(mark)[1].get(c)


class _Bad(Exception):
    """args: how many characters or bytes are wrong; 0: the text ends too early."""


class _Codec:
    """What an encoder and a decoder keep between two calls."""

    def __init__(self, name): self.name, self.state = name, self.START

    def encode(self, s, errors, final):
        """The bytes and how many characters are left for the next call."""
        out, i = [], 0
        while i < len(s):
            try:
                n = self.put(s, i, final, out)
            except _Bad as e:
                if not e.args[0]:
                    break
                n = 0
            if n:
                i += n
                continue
            if errors == "ignore":
                i += 1
                continue
            if errors == "strict":
                raise UnicodeEncodeError(self.name, s, i, i + 1, "illegal multibyte sequence")
            if errors == "replace":
                new, to = "?", i + 1
            else:
                r = codecs.lookup_error(errors)(UnicodeEncodeError(self.name, s, i, i + 1, "illegal multibyte sequence"))
                if not isinstance(r, tuple) or len(r) != 2 or not isinstance(r[0], (str, bytes)) or not isinstance(r[1], int):
                    raise TypeError("encoding error handler must return (str, int) tuple")
                new, to = r
            if isinstance(new, bytes):
                out.append(new)
            else:
                rest = self.encode(new, "strict", True)
                out.append(rest[0])
            to = to + len(s) if to < 0 else to
            if not 0 <= to <= len(s):
                raise IndexError(f"position {to} from error handler out of bounds")
            i = to
        if final:
            self.finish(out)
        return b"".join(out), len(s) - i

    def decode(self, b, errors, final):
        """The text and how many bytes are left for the next call."""
        out, i = [], 0
        while i < len(b):
            try:
                i += self.get(b, i, out)
                continue
            except _Bad as e:
                n = e.args[0]
            why = "illegal multibyte sequence"
            if not n:
                if not final:
                    break
                n, why = len(b) - i, "incomplete multibyte sequence"
            if errors == "strict":
                raise UnicodeDecodeError(self.name, b, i, i + n, why)
            if errors == "ignore":
                i += n
                continue
            if errors == "replace":
                out.append("\ufffd")
                i += n
                continue
            r = codecs.lookup_error(errors)(UnicodeDecodeError(self.name, b, i, i + n, why))
            if not isinstance(r, tuple) or len(r) != 2 or not isinstance(r[0], str) or not isinstance(r[1], int):
                raise TypeError("decoding error handler must return (str, int) tuple")
            out.append(r[0])
            to = r[1] + len(b) if r[1] < 0 else r[1]
            if not 0 <= to <= len(b):
                raise IndexError(f"position {to} from error handler out of bounds")
            i = to
        return "".join(out), len(b) - i


class _Iso(_Codec):
    START = (_ASCII, _ASCII, _ASCII, False, False)           # the sets G0, G1 and G2; shifted to G1; inside an escape sequence of others
    SETS = {
        "iso2022_kr": (_KS,), "iso2022_jp": (_JIS, _ROMAN, _OLD), "iso2022_jp_1": (_JIS, _JIS2, _ROMAN, _OLD),
        "iso2022_jp_2": (_JIS, _JIS2, _KS, _GB, _ROMAN, _OLD, _LATIN1, _GREEK), "iso2022_jp_3": (_X1, _JIS, _X1, _X2),
        "iso2022_jp_2004": (_Y1, _JIS, _Y1, _X2), "iso2022_jp_ext": (_JIS, _JIS2, _ROMAN, _KANA, _OLD)}

    def __init__(self, name):
        super().__init__(name)
        self.sets, self.shifts = self.SETS[name], name == "iso2022_kr"

    def put(self, s, i, final, out):
        g0, g1, g2, shifted, other = self.state
        c, n = s[i], 1
        if c < "\x80":
            if g0 != _ASCII:
                out.append(b"\x1b(B")
            if shifted:
                out.append(b"\x0f")
            out.append(c.encode())
            self.state = _ASCII, g1, g2, False, other
            return 1
        code = None
        for k, mark in enumerate(self.sets):
            if k == 0 and mark in (_X1, _Y1):            # first of all the characters made of two
                pairs = _pairs(mark)
                if c in pairs:
                    if i + 1 == len(s) and not final:
                        raise _Bad(0)
                    code = pairs[c].get(s[i + 1:i + 2])
                if code is None:
                    continue
                n = 2
            else:
                code = _encode_one(mark, c)
                if mark == _X2 and c == ("\u9b1c" if self.name == "iso2022_jp_3" else "\u9b1d"):
                    code = None
            if code is not None:
                break
        if code is None:
            raise _Bad(1)
        if self.shifts:
            if g1 != mark:
                out.append(b"\x1b$)" + bytes((mark & 0x7F,)))
            if not shifted:
                out.append(b"\x0e")
            self.state = g0, mark, g2, True, other
        else:
            if g0 != mark:
                out.append((b"\x1b(" if mark < _WIDE else b"\x1b$" if mark == _JIS else b"\x1b$(") + bytes((mark & 0x7F,)))
            self.state = mark, g1, g2, shifted, other
        out.append(code)
        return n

    def finish(self, out):
        g0, g1, g2, shifted, other = self.state
        if shifted:
            out.append(b"\x0f")
        if g0 != _ASCII:
            out.append(b"\x1b(B")
        self.state = _ASCII, g1, g2, False, other

    def get(self, b, i, out):
        g0, g1, g2, shifted, other = self.state
        c = b[i]
        if other:
            out.append(chr(c))
            self.state = g0, g1, g2, shifted, not 0x40 <= c <= 0x5A
            return 1
        if c == 0x1B:
            if i + 1 >= len(b):
                raise _Bad(0)
            if b[i + 1] in b"()$.&":
                return self.escape(b, i)
            if self.name == "iso2022_jp_2" and b[i + 1] == 0x4E:       # one character of G2
                if i + 2 >= len(b):
                    raise _Bad(0)
                x = b[i + 2]
                if g2 == _LATIN1 and x < 0x80:
                    out.append(chr(x + 0x80))
                elif g2 == _GREEK and (t := _greek(x ^ 0x80)):
                    out.append(t)
                elif g2 == _ASCII and x < 0x80:
                    out.append(chr(x))
                else:
                    raise _Bad(3)
                return 3
            out.append("\x1b")
            self.state = g0, g1, g2, shifted, True
            return 1
        if self.shifts and c in (0x0E, 0x0F):
            self.state = g0, g1, g2, c == 0x0E, other
            return 1
        if c == 0x0A:
            self.state = g0, g1, g2, False, other
        mark = g1 if shifted else g0
        if c >= 0x80:
            raise _Bad(1)
        if c < 0x20 or mark == _ASCII:
            out.append(chr(c))
            return 1
        n = 2 if mark >= _WIDE else 1
        if i + n > len(b):
            raise _Bad(0)
        t = _decode_one(mark, b[i:i + n])
        if t is None:
            raise _Bad(n)
        out.append(t)
        return n

    def escape(self, b, i):
        k, left = 1, len(b) - i
        size = 0
        while k < 16:
            if k >= left:
                raise _Bad(0)
            if 0x40 <= b[i + k] <= 0x5A:
                size = k + 1
                break
            if not self.shifts and k + 1 < left and b[i + k:i + k + 2] == b"&@":
                k += 2
            k += 1
        if not size:
            raise _Bad(1)
        e = b[i:i + size]
        if size == 3 and e[1] == 0x24:
            mark, at = e[2] | _WIDE, 0
        elif size == 3 and (e[1] in b"()" or e[1] == 0x2E and self.name == "iso2022_jp_2"):
            mark, at = e[2], b"().".index(e[1])
        elif size == 4 and e[1] == 0x24 and e[2] in b"()":
            mark, at = e[3] | _WIDE, b"()".index(e[2])
        elif size == 6 and not self.shifts and e[3:] == b"\x1b$B":
            mark, at = _JIS, 0
        else:
            raise _Bad(size)
        if mark != _ASCII and mark not in self.sets:
            raise _Bad(size)
        state = list(self.state)
        state[at] = mark
        self.state = tuple(state)
        return size


def _greek(c):
    if c < 0xA0 or c < 0xC0 and 0x288F3BC9 >> c - 0xA0 & 1:
        return chr(c)
    if 0xB4 <= c <= 0xFE and (c >= 0xD4 or 0xBFFFFD77 >> c - 0xB4 & 1):
        return chr(0x2D0 + c)
    return {0xA1: "\u2018", 0xA2: "\u2019", 0xAF: "\u2015"}.get(c)


_two = {}
def _pairs(mark):
    """The characters made of two: {first: {second: bytes}}."""
    if mark not in _two:
        _two[mark] = {}
        for t, b in _table(mark)[1].items():
            if len(t) == 2:
                _two[mark].setdefault(t[0], {})[t[1]] = b
    return _two[mark]


class _Hz(_Codec):
    START = False                                  # inside ~{ ~}

    def put(self, s, i, final, out):
        c = s[i]
        if c < "\x80":
            out.append((b"~}" if self.state else b"") + (b"~~" if c == "~" else c.encode()))
            self.state = False
            return 1
        code = _encode_one(_GB, c)
        if code is None:
            raise _Bad(1)
        out.append(code if self.state else b"~{" + code)
        self.state = True
        return 1

    def finish(self, out):
        if self.state:
            out.append(b"~}")
        self.state = False

    def get(self, b, i, out):
        c = b[i]
        if c == 0x7E:
            if i + 1 >= len(b):
                raise _Bad(0)
            x = b[i + 1]
            if self.state and x == 0x7D or not self.state and x == 0x7B:
                self.state = not self.state
            elif self.state or x not in b"~\n":
                raise _Bad(1)
            elif x == 0x7E:
                out.append("~")
            return 2
        if c >= 0x80:
            raise _Bad(1)
        if not self.state:
            out.append(chr(c))
            return 1
        if i + 1 >= len(b):
            raise _Bad(0)
        t = _table(_GB)[0].get(b[i:i + 2])
        if t is None:
            raise _Bad(1)
        out.append(t)
        return 2


def _new(name): return _Hz(name) if name == "hz" else _Iso(name)


def _classes(name):
    class IncrementalEncoder(codecs.IncrementalEncoder):
        def __init__(self, errors="strict"):
            super().__init__(errors)
            self.reset()

        def encode(self, input, final=False):
            text = self._rest + input
            r, left = self._codec.encode(text, self.errors, final)
            self._rest = text[len(text) - left:] if left else ""
            return r

        def reset(self): self._codec, self._rest = _new(name), ""

    class IncrementalDecoder(codecs.IncrementalDecoder):
        def __init__(self, errors="strict"):
            super().__init__(errors)
            self.reset()

        def decode(self, input, final=False):
            data = self._rest + bytes(input)
            r, left = self._codec.decode(data, self.errors, final)
            self._rest = data[len(data) - left:] if left else b""
            return r

        def reset(self): self._codec, self._rest = _new(name), b""
        def getstate(self): return self._rest, _pack(self._codec.state)
        def setstate(self, state): self._rest, self._codec.state = state[0], _unpack(self._codec, state[1])

    return IncrementalEncoder, IncrementalDecoder


def _pack(state): return int(state) if isinstance(state, bool) else state[0] | state[1] << 8 | state[2] << 16 | state[3] << 32 | state[4] << 33
def _unpack(codec, n):
    if codec.START is False:
        return bool(n & 1)
    return codec.START if n == 0 else (n & 255, n >> 8 & 255, n >> 16 & 255, bool(n >> 32 & 1), bool(n >> 33 & 1))


def _add(name, aliases):
    def encode(s, errors="strict"): return _new(name).encode(s, errors or "strict", True)[0], len(s)
    def decode(b, errors="strict"): return _new(name).decode(bytes(b), errors or "strict", True)[0], len(b)
    for key in (name.replace("_", ""), *aliases):
        _viper.add_codec(key, name, encode, decode)
    _codecs._multibyte_classes[name] = lambda: _classes(name)


for _n in _Iso.SETS:
    _add(_n, {"iso2022_jp": ("csiso2022jp",), "iso2022_kr": ("csiso2022kr",)}.get(_n, ()))
_add("hz", ("hzgb", "hzgb2312"))
