"""Python source to a tree of `ast` nodes, for programs that call ast.parse, eval, exec or compile.

`Lexer` makes the tokens, `Parser` is a recursive descent parser over them. Both follow the grammar of Python 3.13,
and the trees have the same positions as those of CPython.
"""
from _ast import *

_KEYWORDS = frozenset(("False", "None", "True", "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del", "elif",
                       "else", "except", "finally", "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal", "not", "or",
                       "pass", "raise", "return", "try", "while", "with", "yield"))
_OPS3 = frozenset(("**=", "//=", ">>=", "<<=", "..."))
_OPS2 = frozenset(("**", "//", ">>", "<<", "<=", ">=", "==", "!=", "->", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "@=", ":="))
_OPS1 = frozenset("+-*/%@&|^~<>()[]{},:.;=")
_PREFIXES = frozenset(("r", "u", "b", "f", "br", "rb", "fr", "rf"))
_CLOSE = {")": "(", "]": "[", "}": "{"}
_ESCAPES = {"\n": "", "\\": "\\", "'": "'", '"': '"', "a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}
_BINOPS = {"|": (1, BitOr), "^": (2, BitXor), "&": (3, BitAnd), "<<": (4, LShift), ">>": (4, RShift), "+": (5, Add), "-": (5, Sub),
           "*": (6, Mult), "/": (6, Div), "//": (6, FloorDiv), "%": (6, Mod), "@": (6, MatMult)}
_AUGMENTED = {k + "=": v[1] for k, v in _BINOPS.items()} | {"**=": Pow}
_COMPARE = {"==": Eq, "!=": NotEq, "<": Lt, "<=": LtE, ">": Gt, ">=": GtE}
_UNARY = {"-": USub, "+": UAdd, "~": Invert}

# what `ops` holds for the tokens that are not operators or keywords
NEWLINE, INDENT, DEDENT, END = "\n", "\1", "\2", ""
_LAYOUT = (NEWLINE, INDENT, DEDENT, END)


class Lexer:
    """`ops` has the text of operators and keywords, None for names ("N"), numbers ("1"), strings ("S") and f-strings ("F")."""

    def __init__(self, s, filename):
        self.s, self.filename = s, filename
        self.ascii = s.isascii()
        self.ops, self.kinds, self.vals = [], [], []
        self.sl, self.sc, self.el, self.ec = [], [], [], []
        self.pos, self.line, self.ls = 0, 1, 0          # where we are, its line, and where that line starts
        self.brackets, self.comments = [], []

    def col(self, pos):
        return pos - self.ls if self.ascii else len(self.s[self.ls:pos].encode("utf-8", "surrogatepass"))

    def fail(self, msg, pos=None, line=None, ls=None, kind=SyntaxError):
        pos, line, ls = self.pos if pos is None else pos, line or self.line, self.ls if ls is None else ls
        e = self.s.find("\n", ls)
        raise kind(msg, (self.filename, line, pos - ls + 1, self.s[ls:] if e < 0 else self.s[ls:e + 1], line, pos - ls + 1))

    def unfinished(self, msg, *where):
        """An error that more text could cure."""
        try:
            self.fail(msg, *where)
        except SyntaxError as e:
            e.incomplete = True
            raise

    def add(self, op, kind, val, start, end):
        self.ops.append(op)
        self.kinds.append(kind)
        self.vals.append(val)
        self.sl.append(self.line)
        self.sc.append(self.col(start))
        self.el.append(self.line)
        self.ec.append(self.col(end))

    def layout(self, op):
        self.add(op, "", None, self.pos, self.pos)

    def run(self):
        """Tokens of a whole source."""
        s, n = self.s, len(self.s)
        indents, fresh = [0], True
        while True:
            if fresh:                                    # indentation
                i, width = self.pos, 0
                while i < n and s[i] in " \t\f":
                    width = width + 1 if s[i] == " " else (width // 8 + 1) * 8 if s[i] == "\t" else 0
                    i += 1
                if i < n and s[i] == "#":
                    i = s.find("\n", i)
                    i = n if i < 0 else i
                if i >= n:
                    self.pos = i
                    break
                if s[i] == "\n":
                    self.newline(i + 1)
                    continue
                self.pos, fresh = i, False
                if s[i] == "\\" and s[i + 1:i + 2] == "\n":     # the indentation is that of the first line
                    self.newline(i + 2)
                if width > indents[-1]:
                    indents.append(width)
                    self.layout(INDENT)
                while width < indents[-1]:
                    indents.pop()
                    if width > indents[-1]:
                        self.fail("unindent does not match any outer indentation level", kind=IndentationError)
                    self.layout(DEDENT)
            if not self.token(False):
                if self.pos >= n:
                    break
                self.layout(NEWLINE)                     # a "\n" outside of brackets
                self.newline(self.pos + 1)
                fresh = True
        if self.brackets:
            c, pos, line, ls = self.brackets[-1]
            self.unfinished(f"'{c}' was never closed", pos, line, ls)
        if self.ops and self.ops[-1] not in _LAYOUT:
            self.layout(NEWLINE)
        for _ in indents[1:]:
            self.layout(DEDENT)
        self.layout(END)
        return self

    def newline(self, pos):
        self.pos = self.ls = pos
        self.line += 1

    def token(self, inside):
        """Reads one token. False at the end of the line or of the source, and `inside` an f-string also before "}", ":", "!" and "="."""
        s, n, i = self.s, len(self.s), self.pos
        while i < n:
            c = s[i]
            if c == " " or c == "\t" or c == "\f":
                i += 1
            elif c == "#":
                k = i
                i = s.find("\n", i)
                i = n if i < 0 else i
                self.comments.append((k, i))
            elif c == "\n" and (self.brackets or inside):
                self.newline(i + 1)
                i += 1
            elif c == "\\":
                if i + 1 >= n or i + 2 >= n and s[i + 1] == "\n":
                    self.unfinished("unexpected EOF while parsing", i + 1)
                if s[i + 1] != "\n":
                    self.fail("unexpected character after line continuation character", i + 1)
                self.newline(i + 2)
                i += 2
            else:
                break
        self.pos = i
        if i >= n or s[i] == "\n":
            return False
        if c == "_" or c.isalpha() or not c.isascii():
            return self.word(i)
        if c.isdigit() or c == "." and s[i + 1:i + 2].isdigit():
            return self.number(i)
        if c == '"' or c == "'":
            return self.string(i, "")
        if inside and not self.brackets:
            if c in "}:" or c == "!" and s[i + 1:i + 2] != "=" or c == "=" and s[i + 1:i + 2] != "=":
                return False
        op = s[i:i + 3]
        if op not in _OPS3:
            op = s[i:i + 2]
            if op not in _OPS2:
                op = c
                if op not in _OPS1:
                    self.fail(f"invalid character '{c}' (U+{ord(c):04X})" if not c.isascii() else "invalid syntax", i)
        if c in "([{":
            self.brackets.append((c, i, self.line, self.ls))
        elif c in ")]}":
            if not self.brackets:
                self.fail(f"unmatched '{c}'", i)
            b = self.brackets.pop()
            if b[0] != _CLOSE[c]:
                self.fail(f"closing parenthesis '{c}' does not match opening parenthesis '{b[0]}'" + (f" on line {b[2]}" if b[2] != self.line else ""), i)
        self.pos = i + len(op)
        self.add(op, "", None, i, self.pos)
        return True

    def word(self, i):
        s, n, j = self.s, len(self.s), i
        while j < n and (s[j].isalnum() or s[j] == "_" or not s[j].isascii() and ("a" + s[j]).isidentifier()):
            j += 1
        w = s[i:j]
        if j < n and s[j] in "\"'" and j - i < 3 and w.lower() in _PREFIXES:
            return self.string(j, w.lower())
        if not w.isascii() or not w:
            if not w.isidentifier():
                k = next((k for k in range(i, j) if not s[i:k + 1].isidentifier()), i)
                self.fail(f"invalid character '{s[k]}' (U+{ord(s[k]):04X})" if s[k].isprintable() else f"invalid non-printable character U+{ord(s[k]):04X}", k)
            import unicodedata
            val = unicodedata.normalize("NFKC", w)
        else:
            val = w
        self.pos = j
        if w in _KEYWORDS:
            self.add(w, "", None, i, j)
        else:
            self.add(None, "N", val, i, j)
        return True

    def digits(self, i, allowed):
        s, n = self.s, len(self.s)
        while i < n and (s[i] in allowed or s[i] == "_" and s[i + 1:i + 2] and s[i + 1] in allowed and s[i - 1] != "_"):
            i += 1
        return i

    def number(self, i):
        s = self.s
        base = {"x": 16, "o": 8, "b": 2}.get(s[i + 1:i + 2].lower()) if s[i] == "0" else None
        if base:
            j = self.digits(i + 2, {16: "0123456789abcdefABCDEF", 8: "01234567", 2: "01"}[base])
            name = {16: "hexadecimal", 8: "octal", 2: "binary"}[base]
            if j == i + 2:
                self.fail(f"invalid {name} literal", j)
            if s[j:j + 1].isdigit():
                self.fail(f"invalid digit '{s[j]}' in {name} literal", j)
            val = int(s[i + 2:j].replace("_", ""), base)
        else:
            j = self.digits(i, "0123456789")
            whole = True
            if s[j:j + 1] == ".":
                j, whole = self.digits(j + 1, "0123456789"), False
            if s[j:j + 1] in ("e", "E"):
                k = j + 2 if s[j + 1:j + 2] in ("+", "-") else j + 1
                if s[k:k + 1].isdigit():
                    j, whole = self.digits(k, "0123456789"), False
            text = s[i:j].replace("_", "")
            if s[j:j + 1] in ("j", "J"):
                j += 1
                val = complex(0.0, float(text))
            elif not whole:
                val = float(text)
            else:
                if text[0] == "0" and text.strip("0"):
                    self.fail("leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers", i)
                val = int(text)
        if s[j:j + 1] == "_" or s[j:j + 1].isalnum():
            rest = s[j:j + 3]
            if not rest.startswith(("and", "els", "for", "if", "in", "is", "or", "not")):
                self.fail("invalid decimal literal" if not base else f"invalid {name} literal", j)
        self.pos = j
        self.add(None, "1", val, i, j)
        return True

    # ---- strings ----
    def string(self, i, prefix):
        """A string whose quote is at i."""
        s, start = self.s, i - len(prefix)
        q = s[i]
        if s.startswith(q * 3, i):
            q *= 3
        first = len(self.ops)
        self.add(None, "S", None, start, start)
        line, ls, begin = self.line, self.ls, i
        i += len(q)
        if "f" in prefix:
            self.kinds[first] = "F"
            brackets, self.brackets = self.brackets, []
            self.pos = i
            parts = self.pieces(q, "r" in prefix, False)
            self.brackets = brackets
            self.vals[first] = parts
            j = self.pos
        else:
            j = i
            while True:
                j = s.find(q, j)
                if len(q) == 1:
                    e = s.find("\n", i)
                    while 0 <= e and (j < 0 or e < j) and self.escaped(i, e):
                        e = s.find("\n", e + 1)
                    if j < 0 or 0 <= e < j:
                        self.fail(f"unterminated string literal (detected at line {line + s.count(chr(10), i, e if e > 0 else len(s))})", start, line, ls)
                elif j < 0:
                    self.unfinished(f"unterminated triple-quoted string literal (detected at line {line + s.count(chr(10), i)})", start, line, ls)
                if not self.escaped(i, j):
                    break
                j += 1
            body = s[i:j]
            k = body.count("\n")
            if k:
                self.line += k
                self.ls = i + body.rfind("\n") + 1
            if "b" in prefix:
                if not body.isascii():
                    self.fail("bytes can only contain ASCII literal characters", start, line, ls)
                val = body.encode() if "r" in prefix or "\\" not in body else self.unescape(body, True, start, line, ls).encode("latin-1")
            else:
                val = body if "r" in prefix or "\\" not in body else self.unescape(body, False, start, line, ls)
            self.vals[first] = (val, "u" if prefix == "u" and s[start] == "u" else None)
            j += len(q)
        self.pos = j
        self.el[first], self.ec[first] = self.line, self.col(j)
        return True

    def escaped(self, start, i):
        k = i
        while k > start and self.s[k - 1] == "\\":
            k -= 1
        return (i - k) % 2 == 1

    def unescape(self, t, raw_bytes, start, line, ls):
        out, i, n = [], 0, len(t)
        kind = "value" if raw_bytes else "unicode"
        while i < n:
            j = t.find("\\", i)
            if j < 0:
                out.append(t[i:])
                break
            out.append(t[i:j])
            c = t[j + 1:j + 2]
            i = j + 2
            if c in _ESCAPES and c:
                out.append(_ESCAPES[c])
            elif c in "01234567" and c:
                k = j + 1
                while k < n and k < j + 4 and t[k] in "01234567":
                    k += 1
                v = int(t[j + 1:k], 8)
                out.append(chr(v & 255 if raw_bytes else v))
                i = k
            elif c == "x" or c in ("u", "U") and not raw_bytes:
                size = {"x": 2, "u": 4, "U": 8}[c]
                h = t[i:i + size]
                ok = len(h) == size and all(x in "0123456789abcdefABCDEF" for x in h)
                if not ok or int(h, 16) > 0x10FFFF:
                    if raw_bytes:
                        self.fail(f"(value error) invalid \\x escape at position {j}", start, line, ls)
                    good = 0
                    while good < len(h) and h[good] in "0123456789abcdefABCDEF":
                        good += 1
                    why = "illegal Unicode character" if ok else f"truncated \\{c}{'X' * size} escape"
                    self.fail(f"(unicode error) 'unicodeescape' codec can't decode bytes in position {j}-{j + 1 + good}: {why}", start, line, ls)
                out.append(chr(int(h, 16)))
                i += size
            elif c == "N" and not raw_bytes:
                e = t.find("}", i)
                if t[i:i + 1] != "{" or e < 0:
                    self.fail(f"(unicode error) 'unicodeescape' codec can't decode bytes in position {j}-{j + 1}: malformed \\N character escape", start, line, ls)
                import unicodedata
                try:
                    out.append(unicodedata.lookup(t[i + 1:e]))
                except KeyError:
                    self.fail(f"(unicode error) 'unicodeescape' codec can't decode bytes in position {j}-{e}: unknown Unicode character name", start, line, ls)
                i = e + 1
            else:
                out.append("\\" + c)
        return "".join(out)

    def pieces(self, q, raw, spec):
        """The parts of an f-string, up to its quote or, in a format spec, to the "}": (text, position...) and ("", tokens, ...)."""
        s, n, i = self.s, len(self.s), self.pos
        out, text, line, col, start = [], [], self.line, self.col(self.pos), (self.pos, self.line, self.ls)

        def flush(end):
            if text:
                t = "".join(text)
                out.append((t if raw or "\\" not in t else self.unescape(t, False, *start), line, col, self.line, self.col(end)))
                text.clear()

        while True:
            c = s[i:i + 1]
            if not c or c == "\n" and len(q) == 1:
                if spec and c:
                    self.fail("f-string: newlines are not allowed in format specifiers for single quoted f-strings", i)
                self.fail(f"unterminated {'triple-quoted ' if len(q) == 3 else ''}f-string literal (detected at line {self.line})", i)
            if s.startswith(q, i) and (not spec or len(q) == 1 or True):
                if spec:
                    self.fail("f-string: expecting '}'", i)
                flush(i)
                self.pos = i + len(q)
                return out
            if c == "\n":
                text.append(c)
                i += 1
                self.line += 1
                self.ls = i
            elif c == "\\" and not raw and s[i + 1:i + 3] == "N{":
                e = s.find("}", i)
                if e < 0:
                    self.fail("(unicode error) malformed \\N character escape", i)
                text.append(s[i:e + 1])
                i = e + 1
            elif c == "\\":
                d = s[i + 1:i + 2]
                if d in "{}":
                    text.append("\\" if raw else "\\\\")
                    i += 1
                else:
                    if d == "\n":
                        self.line += 1
                        self.ls = i + 2
                    text.append(c + d)
                    i += 2
            elif c == "{" and s[i + 1:i + 2] == "{" and not spec:
                text.append("{")
                i += 2
            elif c == "}":
                if spec:
                    flush(i)
                    self.pos = i
                    return out
                if s[i + 1:i + 2] != "}":
                    self.fail("f-string: single '}' is not allowed", i)
                text.append("}")
                i += 2
            elif c == "{":
                flush(i)
                self.pos = i
                out.append(self.field(q, raw))
                i = self.pos
                line, col, start = self.line, self.col(i), (i, self.line, self.ls)
            else:
                if not text:
                    line, col, start = self.line, self.col(i), (i, self.line, self.ls)
                j = i + 1
                while j < n and s[j] not in "{}\\\n'\"":
                    j += 1
                text.append(s[i:j])
                i = j

    def field(self, q, raw):
        """A replacement field: ("", tokens, line, column, debug text, conversion, spec, end line, end column)."""
        s, line, col, first = self.s, self.line, self.col(self.pos), self.pos
        sub = Lexer(s, self.filename)
        sub.ascii, sub.pos, sub.line, sub.ls = self.ascii, first + 1, self.line, self.ls
        while sub.token(True):
            pass
        if sub.brackets:
            c, pos, at, ls = sub.brackets[-1]
            sub.fail(f"'{c}' was never closed", pos, at, ls)
        c = s[sub.pos:sub.pos + 1]
        if not sub.ops:
            sub.fail(f"f-string: valid expression required before '{c}'" if c else "f-string: expecting a valid expression after '{'")
        sub.layout(END)
        self.pos, self.line, self.ls = sub.pos, sub.line, sub.ls
        debug, conv, spec = None, -1, None
        if c == "=":
            self.pos += 1
            self.comments = sub.comments
            self.blank()
            debug, k = "", first + 1
            for a, b in self.comments:
                debug += s[k:a]
                k = b
            debug += s[k:self.pos]
            c = s[self.pos:self.pos + 1]
        if c == "!":
            conv = s[self.pos + 1:self.pos + 2]
            if conv not in ("r", "s", "a") or s[self.pos + 2:self.pos + 3].isalnum():
                self.fail("f-string: invalid conversion character: expected 's', 'r', or 'a'")
            conv = ord(conv)
            self.pos += 2
            self.blank()
            c = s[self.pos:self.pos + 1]
        if c == ":":
            at = self.line, self.col(self.pos)
            self.pos += 1
            parts = self.pieces(q, raw, True)
            spec = (parts, *at, self.line, self.col(self.pos))
            c = "}"
        if c != "}":
            self.fail("f-string: expecting '}'")
        if debug is not None and conv == -1 and spec is None:
            conv = 114
        self.pos += 1
        return "", sub, line, col, debug, conv, spec, self.line, self.col(self.pos)

    def blank(self):
        while self.s[self.pos:self.pos + 1] in (" ", "\t", "\n", "\f", "#"):
            if self.s[self.pos] == "#":
                k = self.pos
                self.pos = max(self.s.find("\n", self.pos), self.pos + 1)
                self.comments.append((k, self.pos))
                continue
            self.pos += 1
            if self.s[self.pos - 1] == "\n":
                self.line += 1
                self.ls = self.pos


def _place(n, line, col, end_line, end_col):
    n.lineno, n.col_offset, n.end_lineno, n.end_col_offset = line, col, end_line, end_col
    return n


class Parser:
    def __init__(self, lexer):
        self.lexer, self.ops, self.kinds, self.vals = lexer, lexer.ops, lexer.kinds, lexer.vals
        self.sl, self.sc, self.el, self.ec = lexer.sl, lexer.sc, lexer.el, lexer.ec
        self.i = 0

    # ---- tools ----
    def at(self, n, first):
        """Gives n the position from token `first` to the last one taken."""
        k = self.i - 1
        n.lineno, n.col_offset, n.end_lineno, n.end_col_offset = self.sl[first], self.sc[first], self.el[k], self.ec[k]
        return n

    def upto(self, n, first):
        """Position from token `first` to the end of its last block, which can be a ";"."""
        k = self.i - 1
        while self.ops[k] in _LAYOUT:
            k -= 1
        n.lineno, n.col_offset, n.end_lineno, n.end_col_offset = self.sl[first], self.sc[first], self.el[k], self.ec[k]
        return n

    def fail(self, msg="invalid syntax", k=None, kind=SyntaxError, last=None):
        k = self.i if k is None else k
        last = k if last is None else last      # the error goes from one token to the other
        line, col = self.sl[k], self.sc[k]
        lines = self.lexer.s.split("\n")
        text = lines[line - 1] if line <= len(lines) else ""
        if not self.lexer.ascii:
            col = len(text.encode("utf-8", "surrogatepass")[:col].decode("utf-8", "replace"))
        same = self.el[last] == line
        e = kind(msg, (self.lexer.filename, line, col + 1, text + "\n" if line < len(lines) else text, self.el[last], self.ec[last] + 1 if same else 0))
        e.incomplete = all([op in (NEWLINE, INDENT, DEDENT, END) for op in self.ops[k:]]) and (kind is IndentationError or self.ops[k] != NEWLINE)
        raise e

    def take(self, op):
        if self.ops[self.i] == op:
            self.i += 1
            return True
        return False

    def need(self, op):
        if self.ops[self.i] != op:
            self.fail("expected ':'" if op == ":" else f"expected '{op}'" if op in ("(", "in", "import") else "invalid syntax")
        self.i += 1

    def name(self):
        if self.kinds[self.i] != "N":
            self.fail()
        self.i += 1
        return self.vals[self.i - 1]

    def soft(self, word):
        return self.kinds[self.i] == "N" and self.vals[self.i] == word

    # ---- whole sources ----
    def file(self):
        body = []
        while self.ops[self.i] != END:
            if self.ops[self.i] == INDENT:
                self.fail("unexpected indent", kind=IndentationError)
            self.statement(body)
        return Module(body, [])

    def single(self):
        body = []
        while self.take(NEWLINE):
            pass
        self.statement(body)
        while self.take(NEWLINE):
            pass
        if self.ops[self.i] != END:
            self.fail("multiple statements found while compiling a single statement")
        return Interactive(body)

    def eval_input(self):
        n = self.expressions()
        while self.take(NEWLINE):
            pass
        if self.ops[self.i] != END:
            self.fail()
        return Expression(n)

    # ---- statements ----
    def statement(self, body):
        op, i = self.ops[self.i], self.i
        if op is None:
            if self.vals[i] == "match" and self.kinds[i] == "N":
                n = self.match_stmt()
                if n is not None:
                    body.append(n)
                    return
        elif op in _COMPOUND:
            body.append(_COMPOUND[op](self))
            return
        while True:
            body.append(self.simple())
            if not self.take(";"):
                break
            if self.ops[self.i] == NEWLINE:
                break
        if not self.take(NEWLINE):
            self.fail()

    def block(self, what):
        self.need(":")
        body = []
        if self.take(NEWLINE):
            if not self.take(INDENT):
                self.fail(f"expected an indented block after {what[0]} on line {self.sl[what[1]]}", kind=IndentationError)
            while not self.take(DEDENT):
                if self.ops[self.i] == INDENT:
                    self.fail("unexpected indent", kind=IndentationError)
                self.statement(body)
        else:
            if self.ops[self.i] in _COMPOUND:
                self.fail()
            self.statement(body)
        return body

    def simple(self):
        i, op = self.i, self.ops[self.i]
        first = i
        if op in _SIMPLE:
            self.i += 1
            return self.at(_SIMPLE[op](self), i)
        if op is None and self.vals[i] == "type" and self.kinds[i] == "N" and self.kinds[i + 1] == "N" and self.ops[i + 2] in ("=", "["):
            self.i += 1
            k = self.i
            n = self.at(Name(self.name(), Store()), k)
            params = self.type_params()
            self.need("=")
            return self.at(TypeAlias(n, params, self.expression()), i)
        n = self.expressions()
        op = self.ops[self.i]
        if op == "=":
            targets = []
            while self.take("="):
                k = self.i
                value = self.yield_expr() if self.ops[k] == "yield" else self.expressions()
                targets.append(self.store(n, i, not targets and self.ops[self.i] != "="))
                n, i = value, k
            i = first
            return self.at(Assign(targets, value, None), i)
        if op in _AUGMENTED:
            if not isinstance(n, (Name, Attribute, Subscript)):
                self.fail(f"'{_describe(n)}' is an illegal expression for augmented assignment", i)
            self.i += 1
            n.ctx = Store()
            return self.at(AugAssign(n, _AUGMENTED[op](), self.yield_expr() if self.ops[self.i] == "yield" else self.expressions()), i)
        if op == ":":
            if not isinstance(n, (Name, Attribute, Subscript)):
                if self.ops[self.i + 1] == NEWLINE:
                    self.fail()
                self.fail(f"only single target (not {'tuple' if isinstance(n, Tuple) else 'list'}) can be annotated" if isinstance(n, (Tuple, List)) else "illegal target for annotation", i)
            self.i += 1
            n.ctx = Store()
            ann, value = self.expression(), None
            if self.take("="):
                value = self.yield_expr() if self.ops[self.i] == "yield" else self.expressions()
            return self.at(AnnAssign(n, ann, value, int(isinstance(n, Name) and self.ops[i] != "(")), i)
        if isinstance(n, Name) and n.id in ("print", "exec") and self.i == i + 1 and (op is None or op in _STARTS):
            try:
                self.expressions()
            except SyntaxError:
                self.i = i + 1
            else:
                self.fail(f"Missing parentheses in call to '{n.id}'. Did you mean {n.id}(...)?", i)
        return self.at(Expr(n), i)

    def store(self, n, first, alone=False):
        """n as the target of an assignment."""
        if isinstance(n, (Tuple, List)):
            for x in n.elts:
                self.store(x, first)
        elif isinstance(n, Starred):
            self.store(n.value, first)
        elif not isinstance(n, (Name, Attribute, Subscript)):
            what = _describe(n)
            hint = " here. Maybe you meant '==' instead of '='?" if alone and isinstance(n, (Call, BinOp, UnaryOp, Compare, BoolOp, Dict, Set, JoinedStr, Constant, IfExp, Lambda, Await)) and what not in ("True", "False", "None", "ellipsis") else ""
            self.fail(f"cannot assign to {what}{hint}", first)
        n.ctx = Store()
        return n

    def return_stmt(self):
        return Return(None if self.ops[self.i] in (NEWLINE, ";") else self.expressions())

    def raise_stmt(self):
        if self.ops[self.i] in (NEWLINE, ";"):
            return Raise(None, None)
        n = self.expression()
        return Raise(n, self.expression() if self.take("from") else None)

    def global_stmt(self, cls=Global):
        names = [self.name()]
        while self.take(","):
            names.append(self.name())
        return cls(names)

    def nonlocal_stmt(self): return self.global_stmt(Nonlocal)

    def del_stmt(self):
        targets = []
        while self.ops[self.i] not in (NEWLINE, ";"):
            i = self.i
            targets.append(self.delete(self.primary(), i))
            if not self.take(","):
                break
        if not targets or self.ops[self.i] not in (NEWLINE, ";"):
            self.fail()
        return Delete(targets)

    def delete(self, n, first):
        if isinstance(n, (Tuple, List)):
            for x in n.elts:
                self.delete(x, first)
        elif not isinstance(n, (Name, Attribute, Subscript)):
            self.fail(f"cannot delete {_describe(n)}", first)
        n.ctx = Del()
        return n

    def assert_stmt(self):
        n = self.expression()
        return Assert(n, self.expression() if self.take(",") else None)

    def import_stmt(self):
        names = []
        if self.ops[self.i] in (NEWLINE, ";"):
            self.fail("Expected one or more names after 'import'")
        while True:
            i = self.i
            name = self.dotted()
            names.append(self.at(alias(name, self.name() if self.take("as") else None), i))
            if not self.take(","):
                return Import(names)

    def dotted(self):
        name = self.name()
        while self.take("."):
            name += "." + self.name()
        return name

    def from_stmt(self):
        level = 0
        while self.ops[self.i] in (".", "..."):
            level += len(self.ops[self.i])
            self.i += 1
        module = None if level and self.ops[self.i] == "import" else self.dotted()
        self.need("import")
        i = self.i
        if self.take("*"):
            return ImportFrom(module, [self.at(alias("*", None), i)], level)
        if self.ops[i] in (NEWLINE, ";"):
            self.fail("Expected one or more names after 'import'")
        paren, names = self.take("("), []
        while True:
            i = self.i
            name = self.name()
            names.append(self.at(alias(name, self.name() if self.take("as") else None), i))
            if not self.take(","):
                break
            if paren and self.ops[self.i] == ")":
                break
            if not paren and self.ops[self.i] == NEWLINE:
                self.fail("trailing comma not allowed without surrounding parentheses")
        if paren:
            self.need(")")
        return ImportFrom(module, names, level)

    def if_stmt(self):
        i, word = self.i, self.ops[self.i]
        self.i += 1
        test = self.named()
        body = self.block((f"'{word}' statement", i))
        orelse = []
        if self.ops[self.i] == "elif":
            orelse = [self.if_stmt()]
        elif self.ops[self.i] == "else":
            self.i += 1
            orelse = self.block(("'else' statement", self.i - 1))
        return self.upto(If(test, body, orelse), i)

    def orelse(self):
        if not self.take("else"):
            return []
        return self.block(("'else' statement", self.i - 1))

    def while_stmt(self):
        i = self.i
        self.i += 1
        test = self.named()
        body = self.block(("'while' statement", i))
        orelse = self.orelse()
        return self.upto(While(test, body, orelse), i)

    def for_stmt(self, first=None, cls=For):
        i = self.i
        self.i += 1
        target = self.targets()
        self.need("in")
        it = self.expressions()
        body = self.block(("'for' statement", i))
        orelse = self.orelse()
        return self.upto(cls(target, it, body, orelse, None), i if first is None else first)

    def targets(self):
        """What follows `for`."""
        i, items, comma = self.i, [], False
        while True:
            k = self.i
            if self.take("*"):
                n = self.binary(1)
                items.append(self.at(Starred(self.store(n, k), Store()), k))
            else:
                items.append(self.store(self.binary(1), k))
            if not self.take(","):
                break
            comma = True
            if self.ops[self.i] in ("in", "="):
                break
        if comma:
            return self.at(Tuple(items, Store()), i)
        if isinstance(items[0], Starred):
            self.fail("starred assignment target must be in a list or tuple", i)
        return items[0]

    def with_stmt(self, first=None, cls=With):
        i = self.i
        self.i += 1
        items = None
        if self.ops[self.i] == "(":
            k = self.i
            try:
                self.i += 1
                items = [self.with_item()]
                while self.take(","):
                    if self.ops[self.i] == ")":
                        break
                    items.append(self.with_item())
                self.need(")")
                if self.ops[self.i] != ":":
                    items = None
            except SyntaxError:
                items = None
            if items is None:
                self.i = k
        if items is None:
            items = [self.with_item()]
            while self.take(","):
                items.append(self.with_item())
        body = self.block(("'with' statement", i))
        return self.upto(cls(items, body, None), i if first is None else first)

    def with_item(self):
        n, target = self.expression(), None
        if self.take("as"):
            i = self.i
            target = self.store(self.star_or(self.primary), i)
        return withitem(n, target)

    def star_or(self, f):
        i = self.i
        if self.take("*"):
            return self.at(Starred(self.binary(1), Load()), i)
        return f()

    def try_stmt(self):
        i = self.i
        self.i += 1
        body = self.block(("'try' statement", i))
        handlers, star, orelse, final = [], False, [], []
        while self.ops[self.i] == "except":
            k = self.i
            self.i += 1
            group = self.take("*")
            if handlers and group != star:
                self.fail("cannot have both 'except' and 'except*' on the same 'try'")
            star, kind, name = group, None, None
            if self.ops[self.i] != ":":
                kind = self.expression()
                if self.ops[self.i] == ",":
                    self.fail("multiple exception types must be parenthesized", k + 1)
                if self.take("as"):
                    name = self.name()
            elif star:
                self.fail("expected one or more exception types")
            b = self.block((f"'except{'*' if star else ''}' statement", k))
            handlers.append(self.upto(ExceptHandler(kind, name, b), k))
            if kind is None and self.ops[self.i] == "except":
                self.fail("default 'except:' must be last", k)
        if handlers:
            orelse = self.orelse()
        if self.take("finally"):
            final = self.block(("'finally' statement", self.i - 1))
        if not handlers and not final:
            self.fail("expected 'except' or 'finally' block")
        return self.upto((TryStar if star else Try)(body, handlers, orelse, final), i)

    def decorated(self):
        decorators = []
        while self.take("@"):
            decorators.append(self.named())
            if not self.take(NEWLINE):
                self.fail()
        op = self.ops[self.i]
        if op == "def":
            return self.def_stmt(decorators)
        if op == "class":
            return self.class_stmt(decorators)
        if op == "async" and self.ops[self.i + 1] == "def":
            return self.async_stmt(decorators)
        self.fail()

    def async_stmt(self, decorators=()):
        i = self.i
        self.i += 1
        op = self.ops[self.i]
        if op == "def":
            return self.def_stmt(list(decorators), i, AsyncFunctionDef)
        if op == "for":
            return self.for_stmt(i, AsyncFor)
        if op == "with":
            return self.with_stmt(i, AsyncWith)
        self.fail()

    def def_stmt(self, decorators=(), first=None, cls=FunctionDef):
        i = self.i
        self.i += 1
        name = self.name()
        params = self.type_params()
        self.need("(")
        args = self.arguments(")", True)
        self.need(")")
        returns = self.expression() if self.take("->") else None
        body = self.block(("function definition", i))
        return self.upto(cls(name, args, body, list(decorators), returns, None, params), i if first is None else first)

    def class_stmt(self, decorators=()):
        i = self.i
        self.i += 1
        name = self.name()
        params = self.type_params()
        bases, keywords = [], []
        if self.take("("):
            self.call_args(bases, keywords)
            self.need(")")
        body = self.block(("class definition", i))
        return self.upto(ClassDef(name, bases, keywords, body, list(decorators), params), i)

    def type_params(self):
        out = []
        if not self.take("["):
            return out
        while self.ops[self.i] != "]":
            i = self.i
            if self.take("*"):
                name = self.name()
                n = TypeVarTuple(name, self.star_or(self.expression) if self.take("=") else None)
            elif self.take("**"):
                name = self.name()
                n = ParamSpec(name, self.expression() if self.take("=") else None)
            else:
                name = self.name()
                bound = self.expression() if self.take(":") else None
                n = TypeVar(name, bound, self.expression() if self.take("=") else None)
            out.append(self.at(n, i))
            if not self.take(","):
                break
        if not out:
            self.fail("Type parameter list cannot be empty")
        self.need("]")
        return out

    def arguments(self, end, annotated):
        """The parameters of a function, or of a lambda when not `annotated`."""
        po, args, defaults, var, ko, kod, kw = [], [], [], None, [], [], None
        star = False
        while self.ops[self.i] != end:
            i = self.i
            if kw is not None:
                self.fail("arguments cannot follow var-keyword argument")
            if self.take("**"):
                kw = self.param(annotated)
            elif self.take("/"):
                if po or star or not args:
                    self.fail("at least one argument must precede /" if not args else "/ may appear only once" if po else "/ must be ahead of *", i)
                po, args = args, []
            elif self.take("*"):
                if star:
                    self.fail("* argument may appear only once", i)
                star = True
                if self.ops[self.i] == ",":
                    if self.ops[self.i + 1] in (end, "**"):
                        self.fail("named arguments must follow bare *", i)
                elif self.ops[self.i] == end:
                    self.fail("named arguments must follow bare *", i)
                else:
                    var = self.param(annotated, True)
            else:
                a = self.param(annotated)
                d = self.expression() if self.take("=") else None
                if star:
                    ko.append(a)
                    kod.append(d)
                else:
                    args.append(a)
                    if d is not None:
                        defaults.append(d)
                    elif defaults:
                        self.fail("parameter without a default follows parameter with a default", i)
            if not self.take(","):
                break
        if self.ops[self.i] != end:
            self.fail()
        seen = set()
        for a in po + args + ko + ([var] if var else []) + ([kw] if kw else []):
            if a.arg in seen:
                raise SyntaxError(f"duplicate argument '{a.arg}' in function definition", (self.lexer.filename, a.lineno, a.col_offset + 1, None, a.end_lineno, a.end_col_offset + 1))
            seen.add(a.arg)
        return arguments(po, args, var, ko, kod, kw, defaults)

    def param(self, annotated, star=False):
        i = self.i
        name, ann = self.name(), None
        if annotated and self.take(":"):
            ann = self.star_or(self.expression) if star else self.expression()
        return self.at(arg(name, ann, None), i)

    # ---- match ----
    def match_stmt(self):
        """None if this `match` is a plain name."""
        i = self.i
        self.i += 1
        if self.ops[self.i] in ("=", ".", ",", ")", ":", NEWLINE, ";") or self.ops[self.i] in _AUGMENTED:
            self.i = i
            return None
        try:
            subject = self.expressions(self.named)
            if not (self.take(":") and self.take(NEWLINE)):
                self.i = i
                return None
        except SyntaxError:
            self.i = i
            return None
        if not self.take(INDENT):
            self.fail(f"expected an indented block after 'match' statement on line {self.sl[i]}", kind=IndentationError)
        cases = []
        while not self.take(DEDENT):
            k = self.i
            if not self.soft("case"):
                self.fail()
            self.i += 1
            p = self.patterns()
            guard = self.named() if self.take("if") else None
            if self.ops[self.i] not in (":", NEWLINE):
                self.fail()
            body = self.block(("'case' statement", k))
            cases.append(match_case(p, guard, body))
        return self.upto(Match(subject, cases), i)

    def patterns(self):
        i = self.i
        p = self.star_pattern()
        if self.ops[self.i] == "," or isinstance(p, MatchStar):
            items = [p]
            while self.take(","):
                if self.ops[self.i] in (":", "if"):
                    break
                items.append(self.star_pattern())
            if len(items) == 1 and self.ops[self.i - 1] != ",":
                self.fail()
            return self.at(MatchSequence(items), i)
        return p

    def star_pattern(self):
        i = self.i
        if self.take("*"):
            name = self.name()
            return self.at(MatchStar(None if name == "_" else name), i)
        return self.pattern()

    def pattern(self):
        i = self.i
        p = self.closed()
        if self.ops[self.i] == "|":
            items = [p]
            while self.take("|"):
                items.append(self.closed())
            p = self.at(MatchOr(items), i)
        if self.take("as"):
            if self.kinds[self.i] != "N":
                k = self.i
                self.expression()
                self.fail("invalid pattern target", k, last=self.i - 1)
            name = self.name()
            if name == "_":
                self.fail("cannot use '_' as a target", self.i - 1)
            p = self.at(MatchAs(p, name), i)
        return p

    def signed(self):
        i = self.i
        if self.take("-"):
            if self.kinds[self.i] != "1":
                self.fail()
            return self.at(UnaryOp(USub(), self.atom()), i)
        return self.atom()

    def closed(self):
        i, op, kind = self.i, self.ops[self.i], self.kinds[self.i]
        if op in ("None", "True", "False"):
            self.i += 1
            return self.at(MatchSingleton({"None": None, "True": True, "False": False}[op]), i)
        if kind == "1" or op == "-":
            n = self.signed()
            if self.ops[self.i] in ("+", "-"):
                if isinstance(self.vals[self.i - 1], complex):
                    self.fail("real number required in complex literal", self.i - 1)
                o = Add() if self.ops[self.i] == "+" else Sub()
                self.i += 1
                if self.kinds[self.i] != "1":
                    self.fail()
                if not isinstance(self.vals[self.i], complex):
                    self.fail("imaginary number required in complex literal")
                n = self.at(BinOp(n, o, self.atom()), i)
            return self.at(MatchValue(n), i)
        if kind == "S" or kind == "F":
            return self.at(MatchValue(self.strings()), i)
        if kind == "N":
            name = self.name()
            if self.ops[self.i] not in (".", "("):
                return self.at(MatchAs(None, None if name == "_" else name), i)
            n = self.at(Name(name, Load()), i)
            while self.take("."):
                n = self.at(Attribute(n, self.name(), Load()), i)
            if not self.take("("):
                return self.at(MatchValue(n), i)
            ps, names, kps = [], [], []
            while self.ops[self.i] != ")":
                if self.kinds[self.i] == "N" and self.ops[self.i + 1] == "=":
                    names.append(self.name())
                    self.i += 1
                    kps.append(self.pattern())
                else:
                    if names:
                        self.fail("positional patterns follow keyword patterns")
                    ps.append(self.pattern())
                if not self.take(","):
                    break
            self.need(")")
            return self.at(MatchClass(n, ps, names, kps), i)
        if op in ("(", "["):
            self.i += 1
            end, items, comma = ")" if op == "(" else "]", [], False
            while self.ops[self.i] != end:
                items.append(self.star_pattern())
                comma = self.take(",")
                if not comma:
                    break
            if op == "(" and len(items) == 1 and not comma:
                if isinstance(items[0], MatchStar):
                    self.fail()
                self.need(end)
                return items[0]
            self.need(end)
            return self.at(MatchSequence(items), i)
        if op == "{":
            self.i += 1
            keys, ps, rest = [], [], None
            while self.ops[self.i] != "}":
                if self.take("**"):
                    if self.vals[self.i] == "_":
                        self.fail()
                    rest = self.name()
                    self.take(",")
                    break
                else:
                    k = self.i
                    if self.ops[k] in ("None", "True", "False"):
                        keys.append(self.atom())
                    else:
                        v = self.closed()
                        if not isinstance(v, MatchValue):
                            self.fail(k=k + 1 if isinstance(v, (MatchAs, MatchClass)) else k)
                        keys.append(v.value)
                    self.need(":")
                    ps.append(self.pattern())
                if not self.take(","):
                    break
            self.need("}")
            return self.at(MatchMapping(keys, ps, rest), i)
        self.fail()

    # ---- expressions ----
    def expressions(self, one=None):
        """One expression, or a tuple of them."""
        i = self.i
        if self.ops[i] == "yield":
            return self.yield_expr()
        one = one or self.expression
        n = self.star_or(one)
        if self.ops[self.i] != ",":
            if isinstance(n, Starred) and self.ops[self.i] in (NEWLINE, ";", ":"):
                self.fail("can't use starred expression here", i)
            return n
        items = [n]
        while self.take(","):
            if self.ops[self.i] is not None and self.ops[self.i] not in _STARTS:
                break
            items.append(self.star_or(one))
        return self.at(Tuple(items, Load()), i)

    def yield_expr(self):
        i = self.i
        self.i += 1
        if self.take("from"):
            return self.at(YieldFrom(self.expression()), i)
        if self.ops[self.i] is not None and self.ops[self.i] not in _STARTS:
            return self.at(Yield(None), i)
        return self.at(Yield(self.expressions()), i)

    def named(self):
        i = self.i
        if self.kinds[i] == "N" and self.ops[i + 1] == ":=":
            self.i += 2
            t = Name(self.vals[i], Store())
            _place(t, self.sl[i], self.sc[i], self.el[i], self.ec[i])
            return self.at(NamedExpr(t, self.expression()), i)
        n = self.expression()
        if self.ops[self.i] == ":=":
            self.fail(f"cannot use assignment expressions with {_describe(n)}", i)
        return n

    def expression(self):
        i = self.i
        if self.ops[i] == "lambda":
            self.i += 1
            args = self.arguments(":", False)
            self.need(":")
            return self.at(Lambda(args, self.expression()), i)
        n = self.or_test()
        if self.ops[self.i] == "if":
            self.i += 1
            test = self.or_test()
            if not self.take("else"):
                self.fail("expected 'else' after 'if' expression", i)
            return self.at(IfExp(test, n, self.expression()), i)
        return n

    def or_test(self):
        i = self.i
        n = self.and_test()
        if self.ops[self.i] != "or":
            return n
        items = [n]
        while self.take("or"):
            items.append(self.and_test())
        return self.at(BoolOp(Or(), items), i)

    def and_test(self):
        i = self.i
        n = self.not_test()
        if self.ops[self.i] != "and":
            return n
        items = [n]
        while self.take("and"):
            items.append(self.not_test())
        return self.at(BoolOp(And(), items), i)

    def not_test(self):
        i = self.i
        if self.take("not"):
            return self.at(UnaryOp(Not(), self.not_test()), i)
        n = self.binary(1)
        ops, items = [], []
        while True:
            op = self.ops[self.i]
            if op in _COMPARE:
                self.i += 1
                ops.append(_COMPARE[op]())
            elif op == "in":
                self.i += 1
                ops.append(In())
            elif op == "not" and self.ops[self.i + 1] == "in":
                self.i += 2
                ops.append(NotIn())
            elif op == "is":
                self.i += 1
                ops.append(IsNot() if self.take("not") else Is())
            else:
                break
            items.append(self.binary(1))
        return self.at(Compare(n, ops, items), i) if ops else n

    def binary(self, level):
        i = self.i
        n = self.unary()
        while True:
            op = _BINOPS.get(self.ops[self.i])
            if op is None or op[0] < level:
                return n
            self.i += 1
            n = self.at(BinOp(n, op[1](), self.binary(op[0] + 1)), i)

    def unary(self):
        i, op = self.i, self.ops[self.i]
        if op in _UNARY:
            self.i += 1
            return self.at(UnaryOp(_UNARY[op](), self.unary()), i)
        if op == "await":
            self.i += 1
            n = self.at(Await(self.primary()), i)
        else:
            n = self.primary()
        if self.take("**"):
            return self.at(BinOp(n, Pow(), self.unary()), i)
        return n

    def primary(self):
        i = self.i
        n = self.atom()
        while True:
            op = self.ops[self.i]
            if op == ".":
                self.i += 1
                n = self.at(Attribute(n, self.name(), Load()), i)
            elif op == "(":
                self.i += 1
                args, keywords = [], []
                self.call_args(args, keywords)
                self.need(")")
                n = self.at(Call(n, args, keywords), i)
            elif op == "[":
                self.i += 1
                index = self.index()
                self.need("]")
                n = self.at(Subscript(n, index, Load()), i)
            else:
                return n

    def index(self):
        i = self.i
        n = self.star_or(self.slice)
        if self.ops[self.i] != "," and not isinstance(n, Starred):
            return n
        items = [n]
        while self.take(","):
            if self.ops[self.i] == "]":
                break
            items.append(self.star_or(self.slice))
        return self.at(Tuple(items, Load()), i)

    def slice(self):
        i, parts, colons = self.i, [None, None, None], 0
        while True:
            if self.ops[self.i] == ":" and colons < 2:
                self.i += 1
                colons += 1
            elif self.ops[self.i] in ("]", ",") or parts[colons] is not None:
                break
            else:
                parts[colons] = self.named()
        if not colons:
            if parts[0] is None:
                self.fail()
            return parts[0]
        return self.at(Slice(*parts), i)

    def call_args(self, args, keywords):
        """Up to the closing parenthesis, which is left there."""
        opening = self.i - 1
        while self.ops[self.i] != ")":
            i = self.i
            if self.take("*"):
                if keywords and keywords[-1].arg is None:
                    self.fail("iterable argument unpacking follows keyword argument unpacking", i)
                args.append(self.at(Starred(self.expression(), Load()), i))
            elif self.take("**"):
                keywords.append(self.at(keyword(None, self.expression()), i))
            elif self.kinds[i] == "N" and self.ops[i + 1] == "=":
                self.i += 2
                if any(k.arg == self.vals[i] for k in keywords):
                    self.fail(f"keyword argument repeated: {self.vals[i]}", i)
                keywords.append(self.at(keyword(self.vals[i], self.expression()), i))
            else:
                n = self.named()
                if self.ops[self.i] in ("for", "async"):
                    n = GeneratorExp(n, self.comprehensions())
                    if args or keywords or self.ops[self.i] != ")":
                        self.fail("Generator expression must be parenthesized", i)
                    self.i += 1
                    args.append(self.at(n, opening))
                    self.i -= 1
                    return
                if self.ops[self.i] == "=":
                    self.fail('expression cannot contain assignment, perhaps you meant "=="?', i)
                if keywords:
                    self.fail("positional argument follows keyword argument unpacking" if keywords[-1].arg is None else "positional argument follows keyword argument", i)
                args.append(n)
            if not self.take(","):
                break
        if self.ops[self.i] != ")":
            self.fail("invalid syntax. Perhaps you forgot a comma?" if self.ops[self.i] is None else "invalid syntax")

    def comprehensions(self):
        out = []
        while self.ops[self.i] in ("for", "async"):
            is_async = int(self.take("async"))
            self.need("for")
            target = self.targets()
            self.need("in")
            it, ifs = self.or_test(), []
            while self.take("if"):
                ifs.append(self.or_test() if self.ops[self.i + 1] != ":=" else self.named())
            out.append(comprehension(target, it, ifs, is_async))
        return out

    def atom(self):
        i, kind = self.i, self.kinds[self.i]
        if kind == "N":
            self.i += 1
            return self.at(Name(self.vals[i], Load()), i)
        if kind == "1":
            self.i += 1
            return self.at(Constant(self.vals[i], None), i)
        if kind == "S" or kind == "F":
            return self.strings()
        op = self.ops[i]
        if op in _CONSTANTS:
            self.i += 1
            return self.at(Constant(_CONSTANTS[op], None), i)
        if op == "(":
            self.i += 1
            if self.take(")"):
                return self.at(Tuple([], Load()), i)
            if self.ops[self.i] == "yield":
                n = self.yield_expr()
                self.need(")")
                return n
            n = self.star_or(self.named)
            if self.ops[self.i] in ("for", "async"):
                n = GeneratorExp(n, self.comprehensions())
            elif self.ops[self.i] == "," or isinstance(n, Starred):
                items = [n]
                if self.ops[self.i] != ",":
                    self.fail("cannot use starred expression here", i + 1)
                while self.take(","):
                    if self.ops[self.i] == ")":
                        break
                    items.append(self.star_or(self.named))
                n = Tuple(items, Load())
            else:
                self.need(")")
                return n
            self.need(")")
            return self.at(n, i)
        if op == "[":
            self.i += 1
            items = []
            if self.ops[self.i] != "]":
                items.append(self.star_or(self.named))
                if self.ops[self.i] in ("for", "async"):
                    n = ListComp(items[0], self.comprehensions())
                    self.need("]")
                    return self.at(n, i)
                while self.take(","):
                    if self.ops[self.i] == "]":
                        break
                    items.append(self.star_or(self.named))
            self.close("]")
            return self.at(List(items, Load()), i)
        if op == "{":
            self.i += 1
            return self.at(self.braces(), i)
        if op == INDENT:
            self.fail("unexpected indent", kind=IndentationError)
        self.fail()

    def close(self, op):
        if self.ops[self.i] != op:
            self.fail("invalid syntax. Perhaps you forgot a comma?" if self.ops[self.i] is None else "invalid syntax")
        self.i += 1

    def braces(self):
        if self.take("}"):
            return Dict([], [])
        keys, values = [], []
        if self.ops[self.i] == "**":
            is_dict = True
        else:
            n = self.star_or(self.named)
            if self.ops[self.i] in ("for", "async"):
                n = SetComp(n, self.comprehensions())
                self.need("}")
                return n
            is_dict = self.take(":")
            if is_dict:
                v = self.expression()
                if self.ops[self.i] in ("for", "async"):
                    n = DictComp(n, v, self.comprehensions())
                    self.need("}")
                    return n
                keys.append(n)
                values.append(v)
            else:
                values.append(n)
            if not self.take(","):
                self.close("}")
                return Dict(keys, values) if is_dict else Set(values)
        while self.ops[self.i] != "}":
            if not is_dict:
                values.append(self.star_or(self.named))
            elif self.take("**"):
                keys.append(None)
                values.append(self.binary(1))
            else:
                keys.append(self.expression())
                if not self.take(":"):
                    self.fail("':' expected after dictionary key")
                values.append(self.expression())
            if not self.take(","):
                break
        self.close("}")
        return Dict(keys, values) if is_dict else Set(values)

    def strings(self):
        i = self.i
        while self.kinds[self.i] in ("S", "F") and self.kinds[self.i]:
            self.i += 1
        kinds = self.kinds[i:self.i]
        if "F" not in kinds:
            vals = [v[0] for v in self.vals[i:self.i]]
            if any(isinstance(v, bytes) != isinstance(vals[0], bytes) for v in vals):
                self.fail("cannot mix bytes and nonbytes literals", i)
            return self.at(Constant(vals[0] if len(vals) == 1 else vals[0][:0].join(vals), self.vals[i][1]), i)
        parts = []
        for k in range(i, self.i):
            if self.kinds[k] == "S":
                if isinstance(self.vals[k][0], bytes):
                    self.fail("cannot mix bytes and nonbytes literals", i)
                parts.append((self.vals[k][0], self.sl[k], self.sc[k], self.el[k], self.ec[k], self.vals[k][1]))
            else:
                parts += self.vals[k]
        return self.at(JoinedStr(self.joined(parts)), i)

    def joined(self, parts):
        out = []

        def text(t, line, col, end_line, end_col, kind=None):
            if not t:
                return
            if out and isinstance(out[-1], Constant):
                last = out[-1]
                last.value += t
                last.end_lineno, last.end_col_offset = end_line, end_col
            else:
                out.append(_place(Constant(t, kind), line, col, end_line, end_col))

        for p in parts:
            if p[0] or len(p) < 7:
                text(*p)
                continue
            _, lexer, line, col, debug, conv, spec, end_line, end_col = p
            sub = Parser(lexer)
            n = sub.expressions(sub.named)
            if sub.ops[sub.i] != END:
                sub.fail("f-string: expecting '=', or '!', or ':', or '}'")
            if debug is not None:
                k = debug.count("\n")
                tail = debug if not k else debug[debug.rfind("\n") + 1:]
                text(debug, line, col + 1, line + k, len(tail.encode("utf-8", "surrogatepass")) + (0 if k else col + 1))
            if spec is not None:
                spec = _place(JoinedStr(self.joined(spec[0])), *spec[1:])
            out.append(_place(FormattedValue(n, conv, spec), line, col, end_line, end_col))
        return out


_CONSTANTS = {"None": None, "True": True, "False": False, "...": ...}
_STARTS = frozenset(("(", "[", "{", "-", "+", "~", "not", "lambda", "await", "*", "None", "True", "False", "...", "yield"))
_COMPOUND = {"if": Parser.if_stmt, "while": Parser.while_stmt, "for": Parser.for_stmt, "with": Parser.with_stmt, "try": Parser.try_stmt,
             "def": Parser.def_stmt, "class": Parser.class_stmt, "@": Parser.decorated, "async": Parser.async_stmt}
_SIMPLE = {"return": Parser.return_stmt, "raise": Parser.raise_stmt, "global": Parser.global_stmt, "nonlocal": Parser.nonlocal_stmt,
           "del": Parser.del_stmt, "assert": Parser.assert_stmt, "import": Parser.import_stmt, "from": Parser.from_stmt,
           "pass": lambda p: Pass(), "break": lambda p: Break(), "continue": lambda p: Continue()}


def _describe(n):
    """How error messages call an expression."""
    if isinstance(n, Constant):
        return {"None": "None", "True": "True", "False": "False", "Ellipsis": "ellipsis"}.get(repr(n.value), "literal")
    return _NAMES.get(type(n).__name__, "expression")


_NAMES = {"Call": "function call", "BinOp": "expression", "UnaryOp": "expression", "BoolOp": "expression", "Compare": "comparison", "Dict": "dict literal",
          "Set": "set display", "JoinedStr": "f-string expression", "FormattedValue": "f-string expression", "IfExp": "conditional expression",
          "Lambda": "lambda", "GeneratorExp": "generator expression", "ListComp": "list comprehension", "SetComp": "set comprehension",
          "DictComp": "dict comprehension", "Yield": "yield expression", "YieldFrom": "yield expression", "Await": "await expression",
          "NamedExpr": "named expression", "Tuple": "tuple", "List": "list", "Starred": "starred", "Name": "name", "Attribute": "attribute", "Subscript": "subscript"}


def text_of(source):
    """The text of a source, which can be bytes with a coding line."""
    if isinstance(source, str):
        s = source
    else:
        b = bytes(source)
        enc = "utf-8"
        if b.startswith(b"\xef\xbb\xbf"):
            b = b[3:]
        else:
            for line in b.split(b"\n", 2)[:2]:
                line = line.strip()
                if line.startswith(b"#") and b"coding" in line:
                    rest = line[line.index(b"coding") + 6:]
                    if rest[:1] in (b":", b"="):
                        word = rest[1:].strip().decode("latin-1")
                        k = 0
                        while k < len(word) and (word[k].isalnum() or word[k] in "-_."):
                            k += 1
                        enc = word[:k] or enc
                if line and not line.startswith(b"#"):
                    break
        s = b.decode(enc)
    if s.startswith("\ufeff"):
        s = s[1:]
    if "\0" in s:
        raise SyntaxError("source code string cannot contain null bytes")
    return s.replace("\r\n", "\n").replace("\r", "\n") if "\r" in s else s


def parse(source, filename="<unknown>", mode="exec"):
    s = text_of(source)
    if mode == "eval":
        s = s.lstrip(" \t")
    p = Parser(Lexer(s, filename).run())
    if mode == "exec":
        return p.file()
    if mode == "eval":
        return p.eval_input()
    if mode == "single":
        return p.single()
    raise ValueError("compile() mode must be 'exec', 'eval' or 'single'")
