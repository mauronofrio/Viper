"""The regular expressions of Rust's regex crate, turned into Python's."""
import re
import unicodedata
from functools import lru_cache

from ._errors import SchemaError

SPACE = "\\t-\\r \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000"
WORD = "a-zA-Z0-9_"
POSIX = {"alnum": "0-9A-Za-z", "alpha": "A-Za-z", "ascii": "\\x00-\\x7f", "blank": "\\t ", "cntrl": "\\x00-\\x1f\\x7f", "digit": "0-9", "graph": "!-~",
         "lower": "a-z", "print": " -~", "punct": "!-/:-@\\[-`{-~", "space": "\\t-\\r ", "upper": "A-Z", "word": "0-9A-Za-z_", "xdigit": "0-9A-Fa-f"}
LONG = {"letter": "L", "uppercaseletter": "Lu", "lowercaseletter": "Ll", "titlecaseletter": "Lt", "modifierletter": "Lm", "otherletter": "Lo", "mark": "M",
        "nonspacingmark": "Mn", "spacingmark": "Mc", "enclosingmark": "Me", "number": "N", "decimalnumber": "Nd", "digit": "Nd", "letternumber": "Nl",
        "othernumber": "No", "punctuation": "P", "punct": "P", "connectorpunctuation": "Pc", "dashpunctuation": "Pd", "openpunctuation": "Ps",
        "closepunctuation": "Pe", "initialpunctuation": "Pi", "finalpunctuation": "Pf", "otherpunctuation": "Po", "symbol": "S", "mathsymbol": "Sm",
        "currencysymbol": "Sc", "modifiersymbol": "Sk", "othersymbol": "So", "separator": "Z", "spaceseparator": "Zs", "lineseparator": "Zl",
        "paragraphseparator": "Zp", "other": "C", "control": "Cc", "cntrl": "Cc", "format": "Cf", "privateuse": "Co", "unassigned": "Cn", "casedletter": "LC",
        "uppercase": "Lu", "lowercase": "Ll", "upper": "Lu", "lower": "Ll", "alphabetic": "ALPHA", "alpha": "ALPHA", "any": "ANY", "ascii": "ASCII",
        "whitespace": "SPACE", "space": "SPACE"}
SHORT = {"l", "lu", "ll", "lt", "lm", "lo", "m", "mn", "mc", "me", "n", "nd", "nl", "no", "p", "pc", "pd", "ps", "pe", "pi", "pf", "po", "s", "sm", "sc", "sk", "so",
         "z", "zs", "zl", "zp", "c", "cc", "cf", "co", "cn", "lc"}


def _code(n):
    return f"\\U{n:08x}"


def _ranges(ok):
    """The inside of a class with the characters of which ok(category, code) is true."""
    out = []
    first = None
    category = unicodedata.category
    for n in range(0x110000):
        if 0xd800 <= n < 0xe000:
            hit = False
        else:
            hit = ok(category(chr(n)), n)
        if hit:
            if first is None:
                first = n
        elif first is not None:
            out.append(_code(first) + ("-" + _code(n - 1) if n - 1 > first else ""))
            first = None
    if first is not None:
        out.append(_code(first) + "-" + _code(0x10ffff))
    return "".join(out)


@lru_cache(None)
def _category(c):
    if c == "LC":
        return _ranges(lambda k, n: k in ("Lu", "Ll", "Lt"))
    if len(c) == 1:
        return _ranges(lambda k, n: k[0] == c)
    return _ranges(lambda k, n: k == c)


@lru_cache(None)
def _words():
    """\\w of Unicode: letters, marks, digits, connectors, joiners."""
    return _ranges(lambda k, n: k[0] in "LM" or k in ("Nd", "Nl", "Pc") or n in (0x200c, 0x200d) or 0x24b6 <= n <= 0x24e9 or 0x1f130 <= n <= 0x1f149
                   or 0x1f150 <= n <= 0x1f169 or 0x1f170 <= n <= 0x1f189)


class _Bad(Exception):
    def __init__(self, text, start, end=None):
        self.text = text
        self.start = start
        self.end = start + 1 if end is None else end


class _Reader:
    def __init__(self, s, wide):
        self.s = s
        self.i = 0
        self.wide = wide                 # texts beyond ASCII: \w as Unicode wants it
        self.flags = {"i": False, "m": False, "s": False, "x": False, "U": False, "u": True, "R": False}
        self.names = set()

    def look(self, k=1):
        return self.s[self.i:self.i + k]

    def blanks(self):
        if self.flags["x"]:
            while self.i < len(self.s):
                c = self.s[self.i]
                if c.isspace():
                    self.i += 1
                elif c == "#":
                    while self.i < len(self.s) and self.s[self.i] != "\n":
                        self.i += 1
                else:
                    break

    def alternatives(self, opened):
        """Up to the end or the closing parenthesis; flags changed inside end with it."""
        before = dict(self.flags)
        out = []
        while True:
            self.blanks()
            c = self.look()
            if not c:
                if opened is not None:
                    raise _Bad("unclosed group", opened)
                break
            if c == ")":
                if opened is None:
                    raise _Bad("unopened group", self.i)
                break
            if c == "|":
                self.i += 1
                out.append("|")
                continue
            out.append(self.repeated())
        self.flags = before
        return "".join(out)

    def repeated(self):
        start = self.i
        c = self.look()
        if c in "*+?":
            raise _Bad("repetition operator missing expression", start)
        if c == "{":
            raise _Bad("repetition operator missing expression", start)
        r = self.atom()
        if r is None:
            return ""
        first = True
        while True:
            self.blanks()
            c = self.look()
            at = self.i
            if c and c in "*+?":
                q = c
                self.i += 1
            elif c == "{":
                e = self.s.find("}", at)
                if e < 0:
                    raise _Bad("unclosed counted repetition", at)
                m = re.fullmatch(r"\s*(\d*)\s*(,?)\s*(\d*)\s*", self.s[at + 1:e], re.A)
                if m is None:
                    raise _Bad("repetition quantifier expects a valid decimal", at + 1)
                low, comma, high = m.groups()
                if not low and not high:
                    raise _Bad("repetition quantifier expects a valid decimal", at + 1)
                if low and high and int(low) > int(high):
                    raise _Bad("invalid repetition count range, the start must be <= the end", at, e + 1)
                q = "{" + (low or "0") + comma + high + "}"
                self.i = e + 1
            else:
                return r
            lazy = self.flags["U"]
            if self.look() == "?":
                self.i += 1
                lazy = not lazy
            r = (r if first else f"(?:{r})") + q + ("?" if lazy else "")
            first = False

    def cased(self, r):
        return f"(?i:{r})" if self.flags["i"] else r

    def atom(self):
        c = self.look()
        start = self.i
        if c == "(":
            return self.group()
        if c == "[":
            return self.cased(self.klass())
        if c == "\\":
            return self.escape()
        self.i += 1
        if c == ".":
            if self.flags["s"]:
                return "(?s:.)"
            return "[^\\r\\n]" if self.flags["R"] else "."
        if c == "^":
            return "(?m:^)" if self.flags["m"] else "\\A"
        if c == "$":
            return "(?m:$)" if self.flags["m"] else "\\Z"
        return self.cased(re.escape(c)) if start >= 0 else c

    def group(self):
        start = self.i
        self.i += 1
        if self.look() != "?":
            r = self.alternatives(start)
            self.i += 1
            return f"({r})"
        for x in ("?=", "?!", "?<=", "?<!"):
            if self.look(len(x)) == x:
                raise _Bad("look-around, including look-ahead and look-behind, is not supported", start, start + 1 + len(x))
        for x in ("?P<", "?<"):
            if self.look(len(x)) == x:
                self.i += len(x)
                e = self.s.find(">", self.i)
                if e < 0:
                    raise _Bad("unclosed capture group name", len(self.s) - 1)
                name = self.s[self.i:e]
                if not name:
                    raise _Bad("empty capture group name", e)
                if not re.fullmatch(r"[^\W\d][\w.\[\]]*", name):
                    raise _Bad("invalid capture group character", self.i)
                if name in self.names:
                    raise _Bad("duplicate capture group name", self.i, e)
                self.names.add(name)
                self.i = e + 1
                r = self.alternatives(start)
                self.i += 1
                return f"({r})"
        self.i += 1
        before = dict(self.flags)
        on = True
        while True:
            c = self.look()
            if not c:
                raise _Bad("expected flag but got end of regex", self.i - 1)
            self.i += 1
            if c == "-":
                on = False
            elif c in self.flags:
                self.flags[c] = on
            elif c == ":":
                r = self.alternatives(start)
                self.flags = before
                self.i += 1
                return f"(?:{r})"
            elif c == ")":
                if self.i - start == 3:
                    raise _Bad("repetition operator missing expression", start + 1)
                if not self.flags["u"]:
                    raise _Bad("Unicode mode cannot be turned off here", start, self.i)
                return None
            else:
                raise _Bad("unrecognized flag", self.i - 1)

    def hexa(self, c, start):
        """The character of \\x7f, \\u007f, \\U0000007f or \\x{7f}."""
        if self.look() == "{":
            e = self.s.find("}", self.i)
            t = self.s[self.i + 1:e] if e > 0 else ""
            self.i = e + 1
        else:
            n = {"x": 2, "u": 4, "U": 8}[c]
            t = self.look(n)
            self.i += n
            if len(t) < n:
                raise _Bad("incomplete escape sequence, reached end of pattern prematurely", start, len(self.s))
        if not re.fullmatch("[0-9a-fA-F]+", t):
            raise _Bad("invalid hexadecimal digit", start, self.i)
        n = int(t, 16)
        if n > 0x10ffff or 0xd800 <= n < 0xe000:
            raise _Bad("hexadecimal literal is not a Unicode scalar value", start, self.i)
        return n

    def one(self, inside):
        """What a backslash stands for: ("char", n) or ("set", inside of a class, negated)."""
        start = self.i
        self.i += 1
        c = self.look()
        if not c:
            raise _Bad("incomplete escape sequence, reached end of pattern prematurely", start)
        self.i += 1
        if c in "xuU":
            return "char", self.hexa(c, start)
        if c in "dD":
            return "set", "\\d", c == "D"
        if c in "sS":
            return "set", SPACE, c == "S"
        if c in "wW":
            return "set", _words() if self.wide else WORD, c == "W"
        if c in "pP":
            return self.prop(c == "P", start)
        if c in "aftnrv":
            return "char", ord({"a": "\a", "f": "\f", "t": "\t", "n": "\n", "r": "\r", "v": "\v"}[c])
        if c.isascii() and not c.isalnum() and c not in "<>":
            return "char", ord(c)
        if c.isdigit() and c.isascii():
            raise _Bad("backreferences are not supported", start, self.i)
        if not inside:
            if c == "A":
                return "text", "\\A"
            if c == "z":
                return "text", "\\Z"
            if c in "bB" and self.look() != "{":
                if not self.wide:
                    return "text", "(?a:\\" + c + ")"
                w = _words()
                r = f"(?:(?<=[{w}])(?![{w}])|(?<![{w}])(?=[{w}]))"
                return "text", r if c == "b" else f"(?!{r})"
            if c in "<>":
                w = _words() if self.wide else WORD
                return "text", f"(?<![{w}])(?=[{w}])" if c == "<" else f"(?<=[{w}])(?![{w}])"
        raise _Bad("unrecognized escape sequence", start, self.i)

    def prop(self, no, start):
        if self.look() == "{":
            e = self.s.find("}", self.i)
            if e < 0:
                raise _Bad("incomplete escape sequence, reached end of pattern prematurely", start, len(self.s))
            t = self.s[self.i + 1:e]
            self.i = e + 1
            if t[:1] == "^":
                no = not no
                t = t[1:]
        else:
            t = self.look()
            self.i += 1
        k = re.sub(r"[\s_-]", "", t).lower()
        for x in ("gc=", "generalcategory=", "gc:", "generalcategory:"):
            if k.startswith(x):
                k = k[len(x):]
        c = LONG.get(k) or (("LC" if k == "lc" else k.capitalize()) if k in SHORT else None)
        if c is None:
            raise _Bad(f"Unicode property not found (Viper knows the general categories, not scripts such as `{t}`)", start, self.i)
        if c == "ANY":
            r = "\\U00000000-\\U0010ffff"
        elif c == "ASCII":
            r = "\\x00-\\x7f"
        elif c == "SPACE":
            r = SPACE
        elif c == "ALPHA":
            r = _ranges(lambda k, n: k[0] == "L" or k in ("Nl", "Mn", "Mc"))
        else:
            r = _category(c)
        return "set", r, no

    def escape(self):
        r = self.one(False)
        if r[0] == "text":
            return r[1]
        if r[0] == "char":
            return self.cased(re.escape(chr(r[1])))
        return self.cased(f"[{'^' if r[2] else ''}{r[1]}]")

    def klass(self):
        """[...] as an expression for one character."""
        start = self.i
        self.i += 1
        no = False
        if self.look() == "^":
            no = True
            self.i += 1
        done = None              # what is on the left of the last operator
        op = None
        plain, other = [], []    # the inside of a class, and the expressions that can't be there
        first = True

        def union():
            r = ([f"[{''.join(plain)}]"] if plain else []) + other
            return "(?!)" if not r else r[0] if len(r) == 1 else f"(?:{'|'.join(r)})"

        def join(left, op, right):
            if op is None:
                return right
            if op == "&&":
                return f"(?:(?={right}){left})"
            if op == "--":
                return f"(?:(?!{right}){left})"
            return f"(?:(?!{right}){left}|(?!{left}){right})"
        while True:
            self.blanks()
            c = self.look()
            if not c:
                raise _Bad("unclosed character class", start)
            if c == "]" and not first:
                self.i += 1
                break
            first = False
            if self.look(2) in ("&&", "--", "~~"):
                done = join(done, op, union())
                op = self.look(2)
                self.i += 2
                plain, other = [], []
                continue
            if c == "[":
                m = re.compile(r"\[:(\^?)(\w+):\]").match(self.s, self.i)
                if m and m[2] in POSIX:
                    self.i = m.end()
                    if m[1]:
                        other.append(f"[^{POSIX[m[2]]}]")
                    else:
                        plain.append(POSIX[m[2]])
                else:
                    other.append(self.klass())
                continue
            at = self.i
            a = self.item()
            if a[0] == "set":
                if a[2]:
                    other.append(f"[^{a[1]}]")
                else:
                    plain.append(a[1])
                continue
            self.blanks()
            if self.look() == "-" and self.look(2) not in ("-]", "--"):
                self.i += 1
                self.blanks()
                if not self.look():
                    raise _Bad("unclosed character class", start)
                b = self.item()
                if b[0] == "set":
                    raise _Bad("invalid range boundary, must be a literal", at, self.i)
                if b[1] < a[1]:
                    raise _Bad("invalid character class range, the start must be <= the end", at, self.i)
                plain.append(_code(a[1]) + "-" + _code(b[1]))
            else:
                plain.append(_code(a[1]))
        if done is None and not other:
            r = "".join(plain)
            return f"[{'^' if no else ''}{r}]"
        r = join(done, op, union())
        return f"(?:(?!{r})(?s:.))" if no else r

    def item(self):
        c = self.look()
        if c == "\\":
            return self.one(True)
        self.i += 1
        return "char", ord(c)


def _translated(s, wide):
    return _Reader(s, wide).alternatives(None)


class RustRegex:
    __slots__ = ("pattern", "ascii", "wide")

    def __init__(self, s):
        self.pattern = s
        self.wide = None
        try:
            self.ascii = re.compile(_translated(s, False))
        except _Bad as e:
            raise SchemaError(_message(s, e)) from None
        except (re.error, OverflowError, RecursionError) as e:
            raise SchemaError(f"regex parse error:\n    {s}\nerror: {e}") from None

    def search(self, s):
        if s.isascii():
            return self.ascii.search(s)
        if self.wide is None:
            self.wide = re.compile(_translated(self.pattern, True))
        return self.wide.search(s)


def _message(s, e):
    if "\n" in s:
        n = s.count("\n", 0, e.start)
        rows = s.split("\n")
        col = e.start - (s.rfind("\n", 0, e.start) + 1)
        w = len(str(len(rows)))
        line = "~" * 79
        out = []
        for i, x in enumerate(rows):
            out.append(f"{i + 1:>{w}}: {x}")
            if i == n:
                out.append(" " * (w + 2 + col) + "^" * max(1, e.end - e.start))
        return f"regex parse error:\n{line}\n" + "\n".join(out) + f"\n{line}\nerror: {e.text}"
    return f"regex parse error:\n    {s}\n    {' ' * e.start}{'^' * max(1, e.end - e.start)}\nerror: {e.text}"


compiled = lru_cache(50)(RustRegex)
