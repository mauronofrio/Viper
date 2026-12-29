import _re
import enum
from operator import index as _index


class error(Exception):
    __module__ = "re"

    def __init__(self, msg, pattern=None, pos=None):
        self.msg, self.pattern, self.pos = msg, pattern, pos
        self.lineno = self.colno = None
        if pattern is not None and pos is not None:
            msg = f"{msg} at position {pos}"
            newline = "\n" if isinstance(pattern, str) else b"\n"
            self.lineno = pattern.count(newline, 0, pos) + 1
            self.colno = pos - pattern.rfind(newline, 0, pos)
            if newline in pattern:
                msg = f"{msg} (line {self.lineno}, column {self.colno})"
        super().__init__(msg)


error.__name__ = error.__qualname__ = "PatternError"
PatternError = error


class RegexFlag(enum.IntFlag):
    NOFLAG = 0
    IGNORECASE = 2
    LOCALE = 4
    MULTILINE = 8
    DOTALL = 16
    UNICODE = 32
    VERBOSE = 64
    ASCII = 256


NOFLAG = RegexFlag.NOFLAG
I = IGNORECASE = RegexFlag.IGNORECASE
L = LOCALE = RegexFlag.LOCALE
M = MULTILINE = RegexFlag.MULTILINE
S = DOTALL = RegexFlag.DOTALL
U = UNICODE = RegexFlag.UNICODE
X = VERBOSE = RegexFlag.VERBOSE
A = ASCII = RegexFlag.ASCII
_ESC = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v", "a": "\a", "\\": "\\"}
_BIG = 1 << 62


class Match:
    def __init__(self, pattern, string, spans, pos, endpos):
        self.re = pattern
        self.string = string
        self._t = string if isinstance(string, (str, bytes, bytearray)) else bytes(string)
        self._s = spans
        self.pos = max(0, min(pos, len(string)))
        self.endpos = max(0, min(endpos, len(string)))

    def _i(self, g):
        if isinstance(g, str):
            if g not in self.re.groupindex:
                raise IndexError("no such group")
            return self.re.groupindex[g]
        try:
            g = _index(g)
        except TypeError:
            raise IndexError("no such group") from None
        if not 0 <= g <= self.re.groups:
            raise IndexError("no such group")
        return g

    def _get(self, g, default=None):
        a = self._s[2 * g]
        return default if a < 0 else _re.slice(self._t, a, self._s[2 * g + 1])

    def group(self, *args):
        if not args:
            return self._get(0)
        if len(args) == 1:
            return self._get(self._i(args[0]))
        return tuple([self._get(self._i(g)) for g in args])

    def __getitem__(self, g):
        return self._get(self._i(g))

    def groups(self, default=None):
        return tuple([self._get(i, default) for i in range(1, self.re.groups + 1)])

    def groupdict(self, default=None):
        return {k: self._get(i, default) for k, i in self.re.groupindex.items()}

    def start(self, g=0):
        return self._s[2 * self._i(g)]

    def end(self, g=0):
        return self._s[2 * self._i(g) + 1]

    def span(self, g=0):
        i = self._i(g)
        return self._s[2 * i], self._s[2 * i + 1]

    @property
    def lastindex(self):
        return self._s[-1] or None

    @property
    def regs(self):
        return tuple([self.span(i) for i in range(self.re.groups + 1)])

    def __copy__(self): return self
    def __deepcopy__(self, memo): return self

    @property
    def lastgroup(self):
        i = self.lastindex
        for k, v in self.re.groupindex.items():
            if v == i:
                return k
        return None

    def expand(self, template):
        return _expand(_template(self.re, _text(template)), self)

    def __repr__(self):
        return f"<re.Match object; span={self.span()!r}, match={self.group()!r}>"


def _template(pattern, t):
    out, lit, i, n = [], "", 0, len(t)
    if "\\" not in t:
        return [t]
    while i < n:
        c = t[i]
        i += 1
        if c != "\\":
            lit += c
            continue
        if i >= n:
            raise error("bad escape (end of pattern)")
        c = t[i]
        i += 1
        g = None
        if c == "g":
            j = t.find(">", i)
            if t[i:i + 1] != "<" or j < 0:
                raise error("missing <")
            name = t[i + 1:j]
            i = j + 1
            if name.isdigit():
                g = int(name)
            elif name in pattern.groupindex:
                g = pattern.groupindex[name]
            else:
                raise IndexError(f"unknown group name {name!r}")
        elif c == "0" or c in "123" and len(t[i:i + 2]) == 2 and all(x in "01234567" for x in t[i:i + 2]):
            v, j = int(c), i
            while j < n and j < i + 2 and t[j] in "01234567":
                v = v * 8 + int(t[j])
                j += 1
            lit += chr(v)
            i = j
        elif c.isdigit():
            g = int(c)
            if t[i:i + 1].isdigit():
                g = g * 10 + int(t[i])
                i += 1
        elif c in _ESC:
            lit += _ESC[c]
        elif c.isalpha():
            raise error(f"bad escape \\{c}")
        else:
            lit += "\\" + c
        if g is not None:
            if g > pattern.groups:
                raise error(f"invalid group reference {g}")
            if lit:
                out.append(lit)
                lit = ""
            out.append(g)
    if lit:
        out.append(lit)
    return out


def _expand(parts, m):
    if m.re._bytes:
        return b"".join([p.encode("latin-1") if isinstance(p, str) else m._get(p, b"") for p in parts])
    return "".join([p if isinstance(p, str) else m._get(p, "") for p in parts])


def _text(s):
    return s if isinstance(s, str) else bytes(s).decode("latin-1")


class Pattern:
    def __init__(self, pattern, flags):
        self.pattern, self._bytes = pattern, isinstance(pattern, (bytes, bytearray))
        if not self._bytes and not isinstance(pattern, str):
            raise TypeError("first argument must be string or compiled pattern")
        self._empty = b"" if self._bytes else ""
        try:
            self._p, self.groups, self.groupindex, f = _re.compile(_text(pattern), int(flags) | (256 if self._bytes else 0))
        except ValueError as e:
            raise error(e.args[0], None if e.args[1] is None else pattern, e.args[1]) from None
        self.flags = f & ~256 | int(flags) & 256 if self._bytes else f | (0 if f & 256 else 32)

    def _subject(self, s):
        if isinstance(s, str):
            if self._bytes:
                raise TypeError("cannot use a bytes pattern on a string-like object")
            return s
        if not isinstance(s, (bytes, bytearray)):
            try:
                s = bytes(memoryview(s))
            except TypeError:
                raise TypeError(f"expected string or bytes-like object, got '{type(s).__name__}'") from None
        if not self._bytes:
            raise TypeError("cannot use a string pattern on a bytes-like object")
        return s

    def _run(self, s, pos, endpos, mode):
        r = _re.run(self._p, self._subject(s), pos, endpos, mode)
        return None if r is None else Match(self, s, r, pos, endpos)

    def search(self, string, pos=0, endpos=_BIG):
        return self._run(string, pos, endpos, 0)

    def match(self, string, pos=0, endpos=_BIG):
        return self._run(string, pos, endpos, 1)

    def fullmatch(self, string, pos=0, endpos=_BIG):
        return self._run(string, pos, endpos, 2)

    def finditer(self, string, pos=0, endpos=_BIG):
        mode = 0
        while True:
            m = self._run(string, pos, endpos, mode)
            if m is None:
                return
            yield m
            a, pos = m.span()
            mode = 4 if a == pos else 0    # after an empty match the next one must advance

    def findall(self, string, pos=0, endpos=_BIG):
        return _re.findall(self._p, self._subject(string), pos, endpos)

    def split(self, string, maxsplit=0):
        return _re.split(self._p, self._subject(string), maxsplit)

    def subn(self, repl, string, count=0):
        string = self._subject(string)
        if not callable(repl):
            if type(repl) is str and not self._bytes and "\\" not in repl:
                return _re.sub(self._p, [repl] if repl else [], string, count)
            if isinstance(repl, str) is self._bytes or not isinstance(repl, (str, bytes, bytearray)):
                if isinstance(repl, (str, bytes, bytearray)):
                    if self.search(string) is None:
                        return string, 0
                    raise TypeError("sequence item 0: expected " + ("a bytes-like object, str" if self._bytes else "str instance, bytes") + " found")
                raise TypeError(f"decoding to str: need a bytes-like object, {type(repl).__name__} found")
            parts = _template(self, _text(repl))
            return _re.sub(self._p, [p.encode("latin-1") if isinstance(p, str) else p for p in parts] if self._bytes else parts, string, count)
        out, last, n = [], 0, 0
        for m in self.finditer(string):
            if count and n >= count:
                break
            out.append(_re.slice(string, last, m.start()))
            out.append(repl(m))
            last = m.end()
            n += 1
        out.append(_re.slice(string, last, len(string)))
        return self._empty.join(out), n

    def sub(self, repl, string, count=0):
        return self.subn(repl, string, count)[0]

    def __eq__(self, o):
        return isinstance(o, Pattern) and type(self.pattern) is type(o.pattern) and (self.pattern, self.flags) == (o.pattern, o.flags)

    def __copy__(self): return self
    def __deepcopy__(self, memo): return self
    def __reduce__(self): return compile, (self.pattern, self.flags)

    def __hash__(self):
        return hash((self.pattern, self.flags))

    def __repr__(self):
        return f"re.compile({self.pattern!r}" + "".join([", re." + f for v, f in (
            (2, "IGNORECASE"), (8, "MULTILINE"), (16, "DOTALL"), (64, "VERBOSE"), (256, "ASCII")) if self.flags & v][:1]) + ")"


_re.setup(Pattern, Match)
_cache = {}
_plain = {}         # the patterns that are exactly str and came without flags


def compile(pattern, flags=0):
    if flags == 0 and type(pattern) is str:
        p = _plain.get(pattern)
        if p is None:
            if len(_plain) > 512:
                _plain.clear()
            p = _plain[pattern] = Pattern(pattern, flags)
        return p
    if isinstance(pattern, Pattern):
        if flags:
            raise ValueError("cannot process flags argument with a compiled pattern")
        return pattern
    key = (type(pattern), pattern, int(flags))
    p = _cache.get(key)
    if p is None:
        if len(_cache) > 512:
            _cache.clear()
        p = _cache[key] = Pattern(pattern, flags)
    return p


def search(pattern, string, flags=0):
    return compile(pattern, flags).search(string)


def match(pattern, string, flags=0):
    return compile(pattern, flags).match(string)


def fullmatch(pattern, string, flags=0):
    return compile(pattern, flags).fullmatch(string)


def findall(pattern, string, flags=0):
    return compile(pattern, flags).findall(string)


def finditer(pattern, string, flags=0):
    return compile(pattern, flags).finditer(string)


def split(pattern, string, maxsplit=0, flags=0):
    return compile(pattern, flags).split(string, maxsplit)


def sub(pattern, repl, string, count=0, flags=0):
    return compile(pattern, flags).sub(repl, string, count)


def subn(pattern, repl, string, count=0, flags=0):
    return compile(pattern, flags).subn(repl, string, count)


def escape(s):
    if not isinstance(s, str):
        return escape(_text(s)).encode("latin-1")
    return "".join(["\\" + c if c in "()[]{}?*+-|^$\\.&~# \t\n\r\v\f" else c for c in s])


def purge():
    _cache.clear()
    _plain.clear()


class Scanner:
    """Splits a string in tokens: the first phrase of the lexicon that matches says what to do with the text."""

    def __init__(self, lexicon, flags=0):
        self.lexicon = lexicon
        self._phrases = [(compile(p, flags), action) for p, action in lexicon]

    def scan(self, string):
        out, i = [], 0
        while True:
            for p, action in self._phrases:
                m = p.match(string, i)
                if m is not None:
                    break
            else:
                break
            j = m.end()
            if i == j:
                break
            if callable(action):
                self.match = m
                action = action(self, m.group())
            if action is not None:
                out.append(action)
            i = j
        return out, string[i:]
