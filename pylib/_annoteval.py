"""Evaluates annotations kept as text: names, attributes, subscripts, `|`, displays and literals. Anything else is refused."""
import builtins
import re

_TOKEN = re.compile(r"""\s*(?:(?P<name>[^\W\d]\w*)|(?P<num>\d[\d_]*(?:\.\d*)?(?:[eE][+-]?\d+)?)"""
                    r"""|(?P<str>[rRbBuU]{0,2}(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'))|(?P<op>\.\.\.|[\[\](){}.,|:*+~-]))""")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"', "0": "\0", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


def _escape(m):
    c = m.group(1)
    if c[0] in "xuU" and len(c) > 1:
        return chr(int(c[1:], 16))
    return _ESCAPES.get(c, "\\" + c)


class Code:
    """A parsed expression: nested tuples (kind, ...)."""

    def __init__(self, text):
        self.toks, self.i, pos = [], 0, 0
        text = text.rstrip()
        while pos < len(text):
            m = _TOKEN.match(text, pos)
            if m is None:
                raise SyntaxError("invalid syntax")
            self.toks.append((m.lastgroup, m.group(m.lastgroup)))
            pos = m.end()
        self.tree = self.exprs(None)
        if self.i != len(self.toks):
            raise SyntaxError("invalid syntax")

    def peek(self): return self.toks[self.i][1] if self.i < len(self.toks) and self.toks[self.i][0] == "op" else None

    def take(self, op):
        if self.peek() != op:
            return False
        self.i += 1
        return True

    def need(self, op):
        if not self.take(op):
            raise SyntaxError("invalid syntax")

    def exprs(self, end):
        """One expression, or a tuple when there are commas."""
        items = [self.item()]
        comma = False
        while self.take(","):
            comma = True
            if self.i >= len(self.toks) or self.peek() == end:
                break
            items.append(self.item())
        return ("tuple", items) if comma or items[0][0] == "star" else items[0]

    def item(self): return ("star", self.union()) if self.take("*") else self.union()

    def union(self):
        a = self.unary()
        while self.take("|"):
            a = ("or", a, self.unary())
        return a

    def unary(self):
        if self.take("-"):
            return "neg", self.unary()
        if self.take("+"):
            return self.unary()
        a = self.atom()
        while True:
            if self.take("."):
                if self.i >= len(self.toks) or self.toks[self.i][0] != "name":
                    raise SyntaxError("invalid syntax")
                a = "attr", a, self.toks[self.i][1]
                self.i += 1
            elif self.take("["):
                a = "sub", a, self.exprs("]")
                self.need("]")
            elif self.peek() == "(":
                raise NotImplementedError("Viper: calls inside annotations kept as text are not supported")
            else:
                return a

    def atom(self):
        if self.i >= len(self.toks):
            raise SyntaxError("invalid syntax")
        kind, text = self.toks[self.i]
        self.i += 1
        if kind == "name":
            return ("const", {"None": None, "True": True, "False": False}[text]) if text in ("None", "True", "False") else ("name", text)
        if kind == "num":
            return "const", float(text) if any(c in text for c in ".eE") else int(text)
        if kind == "str":
            q = min(i for i in (text.find("'"), text.find('"')) if i >= 0)
            prefix, body = text[:q].lower(), text[q + 1:-1]
            if "r" not in prefix:
                body = re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|.)", _escape, body)
            return "const", body.encode("latin-1") if "b" in prefix else body
        if text == "...":
            return "const", ...
        if text == "(":
            if self.take(")"):
                return "tuple", []
            a = self.exprs(")")
            self.need(")")
            return a
        if text == "[":
            items = []
            while not self.take("]"):
                items.append(self.item())
                if not self.take(","):
                    self.need("]")
                    break
            return "list", items
        raise SyntaxError("invalid syntax")


def parse(text): return Code(text)


def run(code, globalns, localns=None):
    def items(l):
        out = []
        for x in l:
            if x[0] == "star":
                out.extend(ev(x[1]))
            else:
                out.append(ev(x))
        return out

    def ev(t):
        k = t[0]
        if k == "const":
            return t[1]
        if k == "name":
            for ns in (localns, globalns):
                if ns is not None and t[1] in ns:
                    return ns[t[1]]
            if hasattr(builtins, t[1]):
                return getattr(builtins, t[1])
            raise NameError(f"name {t[1]!r} is not defined", name=t[1])
        if k == "attr":
            return getattr(ev(t[1]), t[2])
        if k == "sub":
            return ev(t[1])[ev(t[2])]
        if k == "or":
            return ev(t[1]) | ev(t[2])
        if k == "neg":
            return -ev(t[1])
        return tuple(items(t[1])) if k == "tuple" else items(t[1])
    # `(*Ts,)[0]` is what typing asks for in place of `*Ts`
    return ev(code.tree)
