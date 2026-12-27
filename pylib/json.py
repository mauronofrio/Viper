class JSONDecodeError(ValueError):
    def __init__(self, msg, doc, pos):
        lineno = doc.count("\n", 0, pos) + 1
        colno = pos - doc.rfind("\n", 0, pos)
        super().__init__(f"{msg}: line {lineno} column {colno} (char {pos})")
        self.msg, self.doc, self.pos, self.lineno, self.colno = msg, doc, pos, lineno, colno


_SHORT = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\f": "\\f", "\b": "\\b"}
_UNESC = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
_WS = " \t\n\r"


def _quote(s, ensure_ascii):
    if s.isascii() and s.isprintable() and '"' not in s and "\\" not in s:
        return '"' + s + '"'
    out = ['"']
    for c in s:
        if c in _SHORT:
            out.append(_SHORT[c])
            continue
        n = ord(c)
        if n < 32 or (ensure_ascii and n > 126):
            if n > 0xFFFF:
                n -= 0x10000
                out.append(f"\\u{0xD800 | n >> 10:04x}\\u{0xDC00 | n & 0x3FF:04x}")
            elif n == 127:
                out.append(c)
            else:
                out.append(f"\\u{n:04x}")
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


class JSONEncoder:
    def __init__(self, *, skipkeys=False, ensure_ascii=True, check_circular=True, allow_nan=True, sort_keys=False,
                 indent=None, separators=None, default=None):
        self.skipkeys = skipkeys
        self.ensure_ascii = ensure_ascii
        self.allow_nan = allow_nan
        self.sort_keys = sort_keys
        self.indent = " " * indent if isinstance(indent, int) else indent
        if separators is not None:
            self.item_separator, self.key_separator = separators
        else:
            self.item_separator, self.key_separator = (", " if indent is None else ","), ": "
        self._default = default

    def default(self, o):
        if self._default is not None:
            return self._default(o)
        raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")

    def encode(self, o):
        out = []
        self._enc(o, out, 0, [])
        return "".join(out)

    def iterencode(self, o):
        yield self.encode(o)

    def _num(self, o):
        if o != o:
            t = "NaN"
        elif o == float("inf"):
            t = "Infinity"
        elif o == float("-inf"):
            t = "-Infinity"
        else:
            return float.__repr__(o)
        if not self.allow_nan:
            raise ValueError("Out of range float values are not JSON compliant: " + repr(o))
        return t

    def _key(self, k):
        if isinstance(k, str):
            return k
        if k is True:
            return "true"
        if k is False:
            return "false"
        if k is None:
            return "null"
        if isinstance(k, int):
            return int.__repr__(k)
        if isinstance(k, float):
            return self._num(k)
        if self.skipkeys:
            return None
        raise TypeError(f"keys must be str, int, float, bool or None, not {type(k).__name__}")

    def _enc(self, o, out, level, active):
        if isinstance(o, str):
            out.append(_quote(o, self.ensure_ascii))
        elif o is None:
            out.append("null")
        elif o is True:
            out.append("true")
        elif o is False:
            out.append("false")
        elif isinstance(o, int):
            out.append(int.__repr__(o))
        elif isinstance(o, float):
            out.append(self._num(o))
        else:
            for a in active:
                if a is o:
                    raise ValueError("Circular reference detected")
            active.append(o)
            nl = "" if self.indent is None else "\n" + self.indent * (level + 1)
            end = "" if self.indent is None else "\n" + self.indent * level
            if isinstance(o, dict):
                items = sorted(o.items()) if self.sort_keys else o.items()
                first = True
                for k, v in items:
                    k = self._key(k)
                    if k is None:
                        continue
                    out.append(("{" if first else self.item_separator) + nl + _quote(k, self.ensure_ascii) + self.key_separator)
                    first = False
                    self._enc(v, out, level + 1, active)
                out.append("{}" if first else end + "}")
            elif isinstance(o, (list, tuple)):
                first = True
                for v in o:
                    out.append(("[" if first else self.item_separator) + nl)
                    first = False
                    self._enc(v, out, level + 1, active)
                out.append("[]" if first else end + "]")
            else:
                self._enc(self.default(o), out, level, active)
            active.pop()


def dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True, allow_nan=True, cls=None, indent=None,
          separators=None, default=None, sort_keys=False):
    return (cls or JSONEncoder)(skipkeys=skipkeys, ensure_ascii=ensure_ascii, allow_nan=allow_nan, indent=indent,
                                separators=separators, default=default, sort_keys=sort_keys).encode(obj)


def dump(obj, fp, **kw):
    fp.write(dumps(obj, **kw))


class _Parser:
    def __init__(self, s, object_hook, parse_float, parse_int, object_pairs_hook):
        self.s = s
        self.n = len(s)
        self.object_hook = object_hook
        self.pairs_hook = object_pairs_hook
        self.parse_float = parse_float or float
        self.parse_int = parse_int or int

    def ws(self, i):
        s, n = self.s, self.n
        while i < n and s[i] in _WS:
            i += 1
        return i

    def value(self, i):
        s = self.s
        c = s[i] if i < self.n else ""
        if c == '"':
            return self.string(i + 1)
        if c == "{":
            return self.obj(i + 1)
        if c == "[":
            return self.arr(i + 1)
        if c == "n" and s[i:i + 4] == "null":
            return None, i + 4
        if c == "t" and s[i:i + 4] == "true":
            return True, i + 4
        if c == "f" and s[i:i + 5] == "false":
            return False, i + 5
        if c and c in "-0123456789":
            return self.number(i)
        if c == "N" and s[i:i + 3] == "NaN":
            return float("nan"), i + 3
        if c == "I" and s[i:i + 8] == "Infinity":
            return float("inf"), i + 8
        raise JSONDecodeError("Expecting value", s, i)

    def number(self, i):
        s, n, b, isf = self.s, self.n, i, False
        if s[i] == "-":
            i += 1
            if s[i:i + 8] == "Infinity":
                return float("-inf"), i + 8
        d = i
        while i < n and "0" <= s[i] <= "9":
            i += 1
            if s[d] == "0":
                break
        if i == d:
            raise JSONDecodeError("Expecting value", s, b)
        if i + 1 < n and s[i] == "." and "0" <= s[i + 1] <= "9":
            isf = True
            i += 1
            while i < n and "0" <= s[i] <= "9":
                i += 1
        if i < n and s[i] in "eE":
            j = i + 1
            if j < n and s[j] in "+-":
                j += 1
            if j < n and "0" <= s[j] <= "9":
                isf = True
                while j < n and "0" <= s[j] <= "9":
                    j += 1
                i = j
        return (self.parse_float if isf else self.parse_int)(s[b:i]), i

    def hex4(self, i):
        h = self.s[i:i + 4]
        if len(h) != 4 or any(c not in "0123456789abcdefABCDEF" for c in h):
            raise JSONDecodeError("Invalid \\uXXXX escape", self.s, i - 1)
        return int(h, 16)

    def string(self, i):
        s, b = self.s, i
        out = []
        while True:
            q = s.find('"', i)
            if q < 0:
                raise JSONDecodeError("Unterminated string starting at", s, b - 1)
            e = s.find("\\", i, q)
            chunk = s[i:q if e < 0 else e]
            if not chunk.isprintable():
                for j, c in enumerate(chunk):
                    if ord(c) < 32:
                        raise JSONDecodeError("Invalid control character at", s, i + j)
            if e < 0:
                if not out:
                    return chunk, q + 1
                out.append(chunk)
                return "".join(out), q + 1
            out.append(chunk)
            c = s[e + 1:e + 2]
            i = e + 2
            if c == "u":
                n = self.hex4(i)
                i += 4
                if 0xD800 <= n < 0xDC00 and s[i:i + 2] == "\\u":
                    lo = self.hex4(i + 2)
                    if 0xDC00 <= lo < 0xE000:
                        n = 0x10000 + ((n - 0xD800) << 10 | (lo - 0xDC00))
                        i += 6
                out.append(chr(n))
            elif c in _UNESC and c:
                out.append(_UNESC[c])
            elif not c:
                raise JSONDecodeError("Unterminated string starting at", s, b - 1)
            else:
                raise JSONDecodeError("Invalid \\escape", s, e)

    def obj(self, i):
        s, pairs = self.s, []
        i = self.ws(i)
        if s[i:i + 1] == "}":
            i += 1
        else:
            while True:
                if s[i:i + 1] != '"':
                    raise JSONDecodeError("Expecting property name enclosed in double quotes", s, i)
                k, i = self.string(i + 1)
                i = self.ws(i)
                if s[i:i + 1] != ":":
                    raise JSONDecodeError("Expecting ':' delimiter", s, i)
                v, i = self.value(self.ws(i + 1))
                pairs.append((k, v))
                i = self.ws(i)
                c = s[i:i + 1]
                if c == "}":
                    i += 1
                    break
                if c != ",":
                    raise JSONDecodeError("Expecting ',' delimiter", s, i)
                comma = i
                i = self.ws(i + 1)
                if s[i:i + 1] == "}":
                    raise JSONDecodeError("Illegal trailing comma before end of object", s, comma)
        if self.pairs_hook is not None:
            return self.pairs_hook(pairs), i
        d = dict(pairs)
        return (d if self.object_hook is None else self.object_hook(d)), i

    def arr(self, i):
        s, out = self.s, []
        i = self.ws(i)
        if s[i:i + 1] == "]":
            return out, i + 1
        while True:
            v, i = self.value(i)
            out.append(v)
            i = self.ws(i)
            c = s[i:i + 1]
            if c == "]":
                return out, i + 1
            if c != ",":
                raise JSONDecodeError("Expecting ',' delimiter", s, i)
            comma = i
            i = self.ws(i + 1)
            if s[i:i + 1] == "]":
                raise JSONDecodeError("Illegal trailing comma before end of array", s, comma)


def loads(s, *, cls=None, object_hook=None, parse_float=None, parse_int=None, parse_constant=None, object_pairs_hook=None):
    if isinstance(s, (bytes, bytearray)):
        s = s.decode("utf-8")
    elif not isinstance(s, str):
        raise TypeError(f"the JSON object must be str, bytes or bytearray, not {type(s).__name__}")
    p = _Parser(s, object_hook, parse_float, parse_int, object_pairs_hook)
    v, i = p.value(p.ws(0))
    i = p.ws(i)
    if i != p.n:
        raise JSONDecodeError("Extra data", s, i)
    return v


def load(fp, **kw):
    return loads(fp.read(), **kw)


class JSONDecoder:
    def __init__(self, **kw):
        self._kw = kw

    def decode(self, s):
        return loads(s, **self._kw)
