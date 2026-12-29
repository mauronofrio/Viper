"""CPython's own tokenizer, the one behind `tokenize`: the same tokens, positions and errors."""
import token as _token

_KINDS = _token.EXACT_TOKEN_TYPES
_NAME, _NUMBER, _STRING, _NEWLINE, _INDENT, _DEDENT, _END = _token.NAME, _token.NUMBER, _token.STRING, _token.NEWLINE, _token.INDENT, _token.DEDENT, _token.ENDMARKER
_OP, _COMMENT, _NL = _token.OP, _token.COMMENT, _token.NL
_FSTART, _FMIDDLE, _FEND = _token.FSTRING_START, _token.FSTRING_MIDDLE, _token.FSTRING_END
_HEX = "0123456789abcdefABCDEF"


class _FString:
    __slots__ = ("quote", "size", "raw", "start", "line_start", "line", "inside", "spec", "depth", "base")

    def __init__(self, quote, size, raw, start, line_start, line):
        self.quote, self.size, self.raw, self.start, self.line_start, self.line = quote, size, raw, start, line_start, line
        self.inside, self.spec, self.depth, self.base = False, False, 0, -1      # inside: in an expression of it


class TokenizerIter:
    def __init__(self, readline, *, encoding=None, extra_tokens=False):
        self.readline, self.encoding, self.extra = readline, encoding, extra_tokens
        self.buf, self.cur, self.start, self.line_start, self.first_start = "", 0, None, 0, 0
        self.lineno = self.first_lineno = 0
        self.eof = self.finished = self.implicit = False
        self.bol, self.indents, self.alts, self.pending = True, [0], [0], 0
        self.parens, self.modes, self.comment_newline = [], [], False
        self.last_line, self.last_lineno = "", -1

    def __iter__(self): return self

    # ---- characters ----
    def next(self):
        if self.cur < len(self.buf):
            c = self.buf[self.cur]
            self.cur += 1
            return c
        return self.next() if self.fill() else ""

    def back(self, c):
        if c:
            self.cur -= 1

    def fill(self):
        if self.eof:
            return False
        if self.start is None and not self.modes:
            self.buf, self.cur = "", 0
        try:
            line = self.readline()
        except StopIteration:
            line = ""
        else:
            if self.encoding is not None:
                if not isinstance(line, bytes):
                    raise TypeError("readline() returned a non-bytes object")
                line = line.decode(self.encoding, "replace")
            elif not isinstance(line, str):
                raise TypeError("readline() returned a non-string object")
        self.line_start = self.cur
        if not line:
            self.eof = True
            return False
        self.implicit = line[-1] != "\n"
        self.buf += line + "\n" if self.implicit else line
        self.lineno += 1
        if "\0" in line:
            self.fail("source code cannot contain null bytes")
        return True

    def fail(self, msg, kind=SyntaxError):
        end = self.buf.find("\n", self.line_start)
        line = self.buf[self.line_start:end if end >= 0 else len(self.buf)].partition("\0")[0]
        at = self.cur - self.line_start
        self.finished = True
        raise kind(msg, ("<string>", self.lineno, at, line, self.lineno, at))

    def fail_line(self, msg, kind=SyntaxError):
        line = self.buf[:-1]
        self.finished = True
        raise kind(msg, ("<string>", self.lineno, len(line) + 1, line, None, None))

    def unfinished(self):
        self.finished = True
        e = SyntaxError("unexpected EOF in multi-line statement")
        e.filename, e.lineno, e.offset, e.end_lineno = "<string>", self.lineno, len(self.buf), self.lineno
        raise e

    def continued(self):
        """After a backslash: only the end of the line can follow."""
        c = self.next()
        if c == "\r":
            c = self.next()
        if c != "\n":
            self.fail_line("unexpected character after line continuation character")
        c = self.next()
        if not c:
            self.unfinished()
        self.back(c)

    # ---- tokens ----
    def __next__(self):
        if self.finished:
            raise StopIteration("EOF")
        mode = self.modes[-1] if self.modes else None
        kind, a, b = self.text(mode) if mode is not None and not mode.inside else self.code(mode)
        if kind == _END:
            self.finished = True
        s = self.buf[a:b] if a is not None else ""
        lit = kind in (_STRING, _FSTART, _FMIDDLE)
        from_ = self.first_start if lit else self.line_start
        first, last = self.first_lineno if lit else self.lineno, self.lineno
        tail = kind == _END or kind == _DEDENT and self.eof
        if self.extra and tail:
            line = ""
        elif self.lineno != self.last_lineno:
            line = self.last_line = self.buf[from_:-1] if self.implicit else self.buf[from_:]
        else:
            line = self.last_line
        col = a - from_ if a is not None and a >= from_ else -1
        end = b - self.line_start if b is not None and b >= self.line_start else -1
        self.last_lineno = first
        if self.extra:
            if tail:
                first = last = first + 1
                col = end = 0
            if _DEDENT < kind < _OP:
                kind = _OP
            elif kind == _NEWLINE:
                if not self.implicit:
                    s = "\r\n" if self.buf[self.start] == "\r" else "\n"
                end += 1
            elif kind == _NL and self.implicit:
                s = ""
        return kind, s, (first, col), (last, end), line

    def indentation(self):
        """The blanks at the start of a line; true if there is nothing else on it."""
        col = alt = cont = 0
        while True:
            c = self.next()
            if c == " ":
                col += 1
                alt += 1
            elif c == "\t":
                col = (col // 8 + 1) * 8
                alt += 1
            elif c == "\f":
                col = alt = 0
            elif c == "\\":
                cont = cont or col
                self.continued()
            else:
                break
        self.back(c)
        if c and c in "#\n\r":
            return True
        if self.parens:
            return False
        if cont:
            col = alt = cont
        top = self.indents[-1]
        if col > top:
            if len(self.indents) >= 100:
                self.cur = len(self.buf)
                self.fail_line("too many levels of indentation", IndentationError)
            if alt <= self.alts[-1]:
                self.tabs()
            self.pending += 1
            self.indents.append(col)
            self.alts.append(alt)
        else:
            while len(self.indents) > 1 and col < self.indents[-1]:
                self.pending -= 1
                self.indents.pop()
                self.alts.pop()
            if col != self.indents[-1]:
                self.cur = len(self.buf)
                self.fail_line("unindent does not match any outer indentation level", IndentationError)
            if alt != self.alts[-1]:
                self.tabs()
        return False

    def tabs(self):
        self.cur = len(self.buf)
        self.fail_line("inconsistent use of tabs and spaces in indentation", TabError)

    def code(self, mode):
        while True:
            self.start = None
            blank = False
            if self.bol:
                self.bol = False
                blank = self.indentation()
            self.start = self.cur
            if self.pending < 0:
                self.pending += 1
                return (_DEDENT, self.cur, self.cur) if self.extra else (_DEDENT, None, None)
            if self.pending > 0:
                self.pending -= 1
                return (_INDENT, 0, self.cur) if self.extra else (_INDENT, None, None)
            self.back(self.next())
            while True:
                self.start = None
                c = self.next()
                while c and c in " \t\f":
                    c = self.next()
                self.start = self.cur - 1 if c else self.cur
                if c != "\\":
                    break
                self.continued()
            start = self.start
            if c == "#":
                while c and c not in "\n\r":
                    c = self.next()
                if self.extra:
                    self.back(c)
                    self.comment_newline = blank
                    return _COMMENT, start, self.cur
            if not c:
                if self.parens:
                    self.unfinished()
                return _END, None, None
            if c.isalpha() or c == "_" or c >= "\x80":
                return self.word(c)
            if c == "\r":
                c = self.next()
            if c == "\n":
                self.bol = True
                if blank or self.parens or self.comment_newline and self.extra:
                    self.comment_newline = False
                    if self.extra:
                        return _NL, start, self.cur
                    continue
                return _NEWLINE, start, self.cur - 1
            if c in "0123456789" or c == "." and self.digit_next():
                return self.number(c)
            if c == "'" or c == '"':
                return self.string(c)
            return self.operator(c, mode)

    def digit_next(self): return self.buf[self.cur:self.cur + 1] in _DIGITS

    def word(self, c):
        start, prefix = self.start, ""
        while c and c in "bBrRuUfF" and (prefix + c.lower()) in _PREFIXES:
            prefix += c.lower()
            c = self.next()
            if c == "'" or c == '"':
                return self.fstring(c, prefix) if "f" in prefix else self.string(c)
        buf, i, n = self.buf, self.cur, len(self.buf)
        if c and (c.isalnum() or c == "_" or c >= "\x80"):
            while i < n and ((d := buf[i]).isalnum() or d == "_" or d >= "\x80"):
                i += 1
            self.cur = i
        else:
            self.back(c)
        if not self.extra and not (name := buf[start:self.cur]).isidentifier():
            k = next(k for k in range(1, len(name) + 1) if not name[:k].isidentifier())
            self.cur, bad = start + k, name[k - 1]
            self.fail(f"invalid character '{bad}' (U+{ord(bad):04X})" if bad.isprintable() else f"invalid non-printable character U+{ord(bad):04X}")
        return _NAME, start, self.cur

    # ---- numbers ----
    def decimal(self):
        """Digits with single underscores between them; the first one has been read."""
        while True:
            c = self.next()
            while c and c in "0123456789":
                c = self.next()
            if c != "_":
                return c
            c = self.next()
            if not c or c not in "0123456789":
                self.back(c)
                self.fail("invalid decimal literal")

    def based(self, digits, what):
        c = self.next()
        while True:
            if c == "_":
                c = self.next()
            if not c or c not in digits:
                if what != "hexadecimal" and c and c in "0123456789":
                    self.fail(f"invalid digit '{c}' in {what} literal")
                self.back(c)
                self.fail(f"invalid {what} literal")
            while c and c in digits:
                c = self.next()
            if c != "_":
                break
        if what != "hexadecimal" and c and c in "0123456789":
            self.fail(f"invalid digit '{c}' in {what} literal")
        return c

    def number(self, c):
        if c == "0":
            c = self.next()
            if c and c in "xX":
                return self.end_number(self.based(_HEX, "hexadecimal"), "hexadecimal")
            if c and c in "oO":
                return self.end_number(self.based("01234567", "octal"), "octal")
            if c and c in "bB":
                return self.end_number(self.based("01", "binary"), "binary")
            nonzero = False
            while True:
                if c == "_":
                    c = self.next()
                    if not c or c not in "0123456789":
                        self.back(c)
                        self.fail("invalid decimal literal")
                if c != "0":
                    break
                c = self.next()
            if c and c in "0123456789":
                nonzero = True
                c = self.decimal()
            if nonzero and not self.extra and not (c and c in ".eEjJ"):
                self.back(c)
                self.fail("leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers")
        elif c != ".":
            c = self.decimal()
        if c == ".":
            c = self.next()
            if c and c in "0123456789":
                c = self.decimal()
        if c and c in "eE":
            e, c = c, self.next()
            if c and c in "+-":
                c = self.next()
                if not c or c not in "0123456789":
                    self.back(c)
                    self.fail("invalid decimal literal")
            elif not c or c not in "0123456789":
                self.back(c)
                if not self.extra:
                    return self.end_number(e, "decimal")
                self.back(e)
                return _NUMBER, self.start, self.cur
            c = self.decimal()
        if c and c in "jJ":
            return self.end_number(self.next(), "imaginary")
        return self.end_number(c, "decimal")

    def end_number(self, c, what):
        self.back(c)
        if not self.extra and c and c < "\x80" and (c.isalnum() or c == "_") and not self.buf.startswith(("and", "else", "for", "if", "in", "is", "or", "not"), self.cur):
            self.fail(f"invalid {what} literal")
        return _NUMBER, self.start, self.cur

    # ---- strings ----
    def opened(self, quote):
        """1 or 3 quotes; 0 if the string is already over."""
        self.first_lineno, self.first_start = self.lineno, self.line_start
        c = self.next()
        if c != quote:
            self.back(c)
            return 1
        c = self.next()
        if c == quote:
            return 3
        self.back(c)
        return 0

    def string(self, quote):
        size, ends, escaped = self.opened(quote), 0, False
        while size and ends != size:
            c = self.next()
            if not c or size == 1 and c == "\n":
                self.unterminated(size, "string", self.start, self.first_start, self.first_lineno, quote, escaped)
            if c == quote:
                ends += 1
                continue
            ends = 0
            if c == "\\":
                c = self.next()
                escaped = escaped or c == quote
                if c == "\r":
                    self.next()
        return _STRING, self.start, self.cur

    def unterminated(self, size, what, start, line_start, line, quote="", escaped=False):
        now = self.lineno
        self.cur, self.line_start, self.lineno = start + 1, line_start, line
        if what == "string" and self.modes and (m := self.modes[-1]).quote == quote and m.size == size:
            self.fail("f-string: expecting '}'")
        self.fail(f"unterminated {'triple-quoted ' if size == 3 else ''}{what} literal (detected at line {now})" + ("; perhaps you escaped the end quote?" if escaped and size == 1 else ""))

    def fstring(self, quote, prefix):
        size = self.opened(quote)
        if not size:                                    # f"": the end is a token of its own
            self.cur -= 1
            size = 1
        if len(self.modes) + 1 >= 150:
            self.fail("too many nested f-strings")
        self.modes.append(_FString(quote, size, "r" in prefix, self.start, self.line_start, self.lineno))
        return _FSTART, self.start, self.cur

    def expression(self, mode):
        mode.base += 1
        if mode.base >= 3:
            self.fail("f-string: expressions nested too deeply")
        mode.inside = True

    def text(self, mode):
        start = self.start = self.cur
        self.first_lineno = self.lineno
        c = self.next()
        if c == "{":
            d = self.next()
            self.back(d)
            self.back(c)
            if d != "{":
                self.expression(mode)
                return self.code(mode)
        else:
            self.back(c)
        for _ in range(mode.size):
            c = self.next()
            if c != mode.quote:
                self.back(c)
                break
        else:
            self.modes.pop()
            return _FEND, start, self.cur
        self.first_start, ends, named = self.line_start, 0, False
        while ends != mode.size:
            c = self.next()
            spec = mode.spec and mode.base >= 0
            if not c or mode.size == 1 and c == "\n":
                if spec and c == "\n":
                    self.back(c)
                    mode.inside, mode.spec = True, False
                    return _FMIDDLE, start, self.cur
                self.unterminated(mode.size, "f-string", mode.start, mode.line_start, mode.line)
            if c == mode.quote:
                ends += 1
                continue
            ends = 0
            if c == "{":
                d = self.next()
                if d == "{" and not spec:
                    return _FMIDDLE, start, self.cur - 1
                self.back(d)
                self.back(c)
                self.expression(mode)
                mode.spec = False
                return _FMIDDLE, start, self.cur
            if c == "}":
                if named:
                    return _FMIDDLE, start, self.cur
                d = self.next()
                if d == "}" and not spec and mode.depth == 0:
                    return _FMIDDLE, start, self.cur - 1
                self.back(d)
                self.back(c)
                mode.inside, mode.spec = True, False
                return _FMIDDLE, start, self.cur
            if c == "\\":
                d = self.next()
                if d == "\r":
                    d = self.next()
                if d and d in "{}":
                    self.back(d)
                elif d == "N" and not mode.raw:
                    d = self.next()
                    if d == "{":
                        named = True
                    else:
                        self.back(d)
        self.cur -= mode.size
        return _FMIDDLE, start, self.cur

    # ---- operators ----
    def operator(self, c, mode):
        start = self.start
        if mode is not None and c == ":" and mode.depth - 1 == mode.base >= 0:
            mode.inside, mode.spec = False, True
            return _KINDS[c], start, self.cur
        d = self.next()
        if d and c + d in _KINDS and c + d != ".." or c + d == "<>":
            e = self.next()
            if not e or c + d + e not in _KINDS:
                self.back(e)
            return _KINDS.get(self.buf[start:self.cur], _token.NOTEQUAL), start, self.cur
        if c == "." and d == ".":
            e = self.next()
            if e == ".":
                return _KINDS["..."], start, self.cur
            self.back(e)
        self.back(d)
        if c in "([{":
            if len(self.parens) >= 200:
                self.fail("too many nested parentheses")
            self.parens.append((c, self.lineno))
            if mode is not None:
                mode.depth += 1
        elif c in ")]}":
            if mode is not None and not mode.depth and c == "}":
                self.fail("f-string: single '}' is not allowed")
            if not self.parens:
                if not self.extra:
                    self.fail(f"unmatched '{c}'")
            else:
                open_, line = self.parens.pop()
                if not self.extra and open_ + c not in ("()", "[]", "{}"):
                    if mode is not None and open_ == "{" and mode.depth - 1 == mode.base:
                        self.fail(f"f-string: unmatched '{c}'")
                    self.fail(f"closing parenthesis '{c}' does not match opening parenthesis '{open_}'" + (f" on line {line}" if line != self.lineno else ""))
            if mode is not None:
                mode.depth -= 1
                if mode.depth < 0:
                    self.fail(f"f-string: unmatched '{c}'")
                if c == "}" and mode.depth == mode.base:
                    mode.base -= 1
                    mode.inside = mode.spec = False
        if not c.isprintable():
            self.fail(f"invalid non-printable character U+{ord(c):04X}")
        return _KINDS.get(c, _OP), start, self.cur


_DIGITS = tuple("0123456789")
_PREFIXES = ("b", "r", "u", "f", "br", "rb", "fr", "rf")
