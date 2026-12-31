"""JSON as the crate jiter reads it: its messages with line and column, and text that stops half way."""
import re

try:
    from _accel import json_quick
except ImportError:                                # in CPython, for the tests
    json_quick = None

OFF, ON, TRAILING = 0, 1, 2


class JsonError(Exception):
    """What is wrong and where; soft = allowed when the text may stop half way."""

    def __init__(self, what, index, soft=False):
        Exception.__init__(self, what)
        self.what = what
        self.index = index
        self.soft = soft

    def describe(self, data):
        i = self.index
        if i < len(data):
            part = data[:i + 1]
            column = i + 1 - (part.rfind(b"\n") + 1)
        else:
            part = data
            column = len(data) - (part.rfind(b"\n") + 1)
        return f"{self.what} at line {part.count(b'\n') + 1} column {column}"


class PairsDict(dict):
    """An object with a key more than once: `pairs` has all of them."""
    __slots__ = ("pairs",)


def plain(v):
    """The same value with ordinary dicts."""
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if type(v) is list:
        return [plain(x) for x in v]
    return v


_plain_run = re.compile(rb'[^"\\\x00-\x1f]*').match
_number = re.compile(rb"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?").match
_blank = re.compile(rb"[ \t\r\n]*").match
_escapes = {34: '"', 92: "\\", 47: "/", 98: "\b", 102: "\f", 110: "\n", 114: "\r", 116: "\t"}
_words = {116: (b"true", True), 102: (b"false", False), 110: (b"null", None), 73: (b"Infinity", float("inf")), 78: (b"NaN", float("nan"))}

EOF_VALUE = "EOF while parsing a value"
EOF_LIST = "EOF while parsing a list"
EOF_OBJECT = "EOF while parsing an object"
EOF_STRING = "EOF while parsing a string"
BAD_NUMBER = "invalid number"


class Parser:
    __slots__ = ("b", "n", "i", "inf", "partial", "depth", "keep", "repeated", "quick", "commas")

    def __init__(self, b, inf, partial, keep):
        self.b = b
        self.n = len(b)
        self.i = 0
        self.inf = inf
        self.partial = partial
        self.depth = 200
        self.keep = keep
        self.repeated = False
        self.commas = True                         # a wrong character in the place of a comma may be where the text stops: so it is in the jiter of pydantic_core, 0.19
        self.quick = json_quick is not None and inf and not partial

    def run(self):
        if self.quick:
            v = json_quick(self.b, self.keep)
            if v is not None:
                return v[0]
        c = self.peek()
        if c < 0:
            raise JsonError(EOF_VALUE, self.i, True)
        v = self.value(c)
        if not self.partial and self.peek() >= 0:
            raise JsonError("trailing characters", self.i)
        return v

    def peek(self):
        """The next byte that isn't blank, -1 at the end."""
        i = self.i
        if i < self.n:
            c = self.b[i]
            if c > 32:
                return c
            i = self.i = _blank(self.b, i).end()
            if i < self.n:
                return self.b[i]
        return -1

    def value(self, c):
        if c == 34:
            return self.string(self.partial == TRAILING)
        if c == 123:
            return self.object()
        if c == 91:
            return self.array()
        if c == 45 or 48 <= c <= 57:
            return self.number()
        w = _words.get(c)
        if w is None:
            raise JsonError("expected value", self.i)
        if c < 97 and not self.inf:
            raise JsonError("expected value", self.i)
        self.word(w[0], self.i)
        return w[1]

    def word(self, w, i):
        b = self.b
        if not b.startswith(w, i):
            for c in w:
                if i >= self.n:
                    raise JsonError(EOF_VALUE, i, True)
                if b[i] != c:
                    raise JsonError("expected ident", i)
                i += 1
        self.i = i + len(w)

    def number(self):
        b, i = self.b, self.i
        m = _number(b, i)
        if m is None:
            i += 1
            if i >= self.n:
                raise JsonError(EOF_VALUE, i, True)
            if b[i] == 73:
                if not self.inf:
                    raise JsonError(BAD_NUMBER, i)
                self.word(b"Infinity", i)
                return float("-inf")
            raise JsonError(BAD_NUMBER, i)
        e = m.end()
        first, last = m.span(1)
        if last - first > 4300:
            raise JsonError("number out of range", first + 4301)
        c = b[e] if e < self.n else 0
        if c == 46 or c == 101 or c == 69 or 48 <= c <= 57:
            if c == 46 and m.end(2) < 0 and m.end(3) < 0:
                raise JsonError(BAD_NUMBER, e + 1) if e + 1 < self.n else JsonError(EOF_VALUE, e + 1, True)
            if (c == 101 or c == 69) and m.end(3) < 0:
                e += 1
                if e < self.n and b[e] in b"+-":
                    e += 1
                raise JsonError(BAD_NUMBER, e) if e < self.n else JsonError(EOF_VALUE, e, True)
            if 48 <= c <= 57:
                raise JsonError(BAD_NUMBER, e)
        self.i = e
        if last == e:
            return int(b[i:e])
        return float(b[i:e])

    def string(self, partial):
        b = self.b
        start = self.i + 1
        e = _plain_run(b, start).end()
        if e < self.n and b[e] == 34:
            self.i = e + 1
            try:
                return b[start:e].decode()
            except UnicodeDecodeError as x:
                if partial and x.reason == "unexpected end of data":
                    return b[start:start + x.start].decode()
                raise JsonError("invalid unicode code point", start + x.start) from None
        parts = bytearray(b[start:e])
        while True:
            if e >= self.n:
                if not partial:
                    raise JsonError(EOF_STRING, e, True)
                self.i = e
                break
            c = b[e]
            if c == 34:
                self.i = e + 1
                break
            if c != 92:
                raise JsonError("control character (\\u0000-\\u001F) found while parsing a string", e)
            e += 1
            if e >= self.n:
                if not partial:
                    raise JsonError(EOF_STRING, e, True)
                self.i = e
                break
            c = b[e]
            if c == 117:
                try:
                    c, e = self.escape(e)
                except JsonError as x:
                    if partial and x.what == EOF_STRING:
                        self.i = x.index
                        break
                    raise
                parts += chr(c).encode()
            else:
                c = _escapes.get(c)
                if c is None:
                    raise JsonError("invalid escape", e)
                parts += c.encode()
            e += 1
            s = e
            e = _plain_run(b, s).end()
            parts += b[s:e]
        try:
            return parts.decode()
        except UnicodeDecodeError as x:
            if partial and x.reason == "unexpected end of data":
                return parts[:x.start].decode()
            raise JsonError("invalid unicode code point", start + x.start) from None

    def four(self, i):
        """The four hex digits after b[i], and where the last one is."""
        if i + 5 > self.n:
            raise JsonError(EOF_STRING, self.n, True)
        n = 0
        for c in self.b[i + 1:i + 5]:
            i += 1
            if 48 <= c <= 57:
                c -= 48
            elif 97 <= c <= 102:
                c -= 87
            elif 65 <= c <= 70:
                c -= 55
            else:
                raise JsonError("invalid escape", i)
            n = n * 16 + c
        return n, i

    def escape(self, i):
        n, i = self.four(i)
        if 0xDC00 <= n <= 0xDFFF:
            raise JsonError("lone leading surrogate in hex escape", i)
        if 0xD800 <= n <= 0xDBFF:
            nx = self.b[i + 1:i + 3]
            if nx == b"\\u":
                m, i = self.four(i + 2)
                if not 0xDC00 <= m <= 0xDFFF:
                    raise JsonError("lone leading surrogate in hex escape", i)
                return ((n - 0xD800) << 10 | m - 0xDC00) + 0x10000, i
            if len(nx) == 2:
                raise JsonError("unexpected end of hex escape", i + (2 if nx[0] == 92 else 1))
            if nx == b"" or nx == b"\\":
                raise JsonError(EOF_STRING, self.n, True)
            raise JsonError("unexpected end of hex escape", i + 1)
        return n, i

    def inner(self, c):
        if self.depth == 0:
            raise JsonError("recursion limit exceeded", self.i)
        self.depth -= 1
        v = self.value(c)
        self.depth += 1
        return v

    def array(self):
        r = []
        depth = self.depth
        try:
            self.i += 1
            c = self.peek()
            if c < 0:
                raise JsonError(EOF_LIST, self.i, True)
            if c == 93:
                self.i += 1
                return r
            while True:
                r.append(self.inner(c))
                c = self.peek()
                if c == 44:
                    self.i += 1
                    c = self.peek()
                    if c < 0:
                        raise JsonError(EOF_VALUE, self.i, True)
                    if c == 93:
                        raise JsonError("trailing comma", self.i)
                elif c == 93:
                    self.i += 1
                    return r
                elif c < 0:
                    raise JsonError(EOF_LIST, self.i, True)
                else:
                    raise JsonError("expected `,` or `]`", self.i, self.commas)
        except JsonError as x:
            if not self.partial or not x.soft:
                raise
            self.depth = depth
            if not self.commas:
                self.i = self.n
            return r

    def key(self, k, r):
        """For who wants to look at a key before its value."""

    def object(self):
        r = {}
        pairs = None
        depth = self.depth
        try:
            self.i += 1
            c = self.peek()
            if c != 34:
                if c < 0:
                    raise JsonError(EOF_OBJECT, self.i, True)
                if c == 125:
                    self.i += 1
                    return r
                raise JsonError("key must be a string", self.i)
            while True:
                k = self.string(False)
                c = self.peek()
                if c != 58:
                    raise JsonError(EOF_OBJECT, self.i, True) if c < 0 else JsonError("expected `:`", self.i)
                self.i += 1
                self.key(k, r)
                c = self.peek()
                if c < 0:
                    raise JsonError(EOF_VALUE, self.i, True)
                v = self.inner(c)
                if self.keep and k in r:
                    if pairs is None:
                        pairs = list(r.items())
                        self.repeated = True
                        r = PairsDict(r)
                        r.pairs = pairs
                    pairs.append((k, v))
                elif pairs is not None:
                    pairs.append((k, v))
                r[k] = v
                c = self.peek()
                if c == 44:
                    self.i += 1
                    c = self.peek()
                    if c != 34:
                        if c < 0:
                            raise JsonError(EOF_VALUE, self.i, True)
                        raise JsonError("trailing comma" if c == 125 else "key must be a string", self.i)
                elif c == 125:
                    self.i += 1
                    return r
                elif c < 0:
                    raise JsonError(EOF_OBJECT, self.i, True)
                else:
                    raise JsonError("expected `,` or `}`", self.i, self.commas)
        except JsonError as x:
            if not self.partial or not x.soft:
                raise
            self.depth = depth
            if not self.commas:
                self.i = self.n
            return r


def parse(data, inf=True, partial=OFF):
    """The value of the JSON text."""
    return Parser(data, inf, partial, False).run()


def partial_mode(v):
    if v is False or v is None:
        return OFF
    if v is True:
        return ON
    if isinstance(v, str):
        if v == "off":
            return OFF
        if v == "on":
            return ON
        if v == "trailing-strings":
            return TRAILING
        raise ValueError(PARTIAL_ERROR)
    raise TypeError(PARTIAL_ERROR)


PARTIAL_ERROR = "Invalid partial mode, should be `'off'`, `'on'`, `'trailing-strings'` or a `bool`"
