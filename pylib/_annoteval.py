"""Evaluates annotations kept as text: every expression, but for f-strings, comprehensions, := and await, which are refused."""
import builtins
import operator
import re

_TOKEN = re.compile(r"""(?:\s|\#[^\n]*|\\\n)*(?:(?P<name>[^\W\d]\w*(?!["'\w]))|(?P<num>0[xX][\da-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?[\d_]+)?[jJ]?)"""
                    r"""|(?P<str>[rRbBuUfF]{0,2}(?:\"\"\"(?:[^\\]|\\.)*?\"\"\"|'''(?:[^\\]|\\.)*?'''|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'))"""
                    r"""|(?P<op>\.\.\.|\*\*|//|<<|>>|<=|>=|==|!=|:=|[\[\](){}.,|:*+~/%@&^<>=-]))""", re.S)
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"', "a": "\a", "b": "\b", "f": "\f", "v": "\v", "\n": ""}
_WORDS = {"and", "or", "not", "in", "is", "if", "else", "lambda", "for", "await", "yield", "async", "from", "as", "import", "class", "def", "return", "while", "with", "del", "pass", "try", "raise", "global", "nonlocal", "assert",
          "break", "continue", "elif", "except", "finally"}
_BINARY = [{"|": operator.or_}, {"^": operator.xor}, {"&": operator.and_}, {"<<": operator.lshift, ">>": operator.rshift}, {"+": operator.add, "-": operator.sub},
           {"*": operator.mul, "/": operator.truediv, "//": operator.floordiv, "%": operator.mod, "@": operator.matmul}]      # from the loosest
_COMPARE = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge, "==": operator.eq, "!=": operator.ne, "is": operator.is_, "is not": operator.is_not,
            "in": lambda a, b: a in b, "not in": lambda a, b: a not in b}
_NO = object()


def _escape(m):
    c = m.group(1)
    if c[0] in "xuU" and len(c) > 1:
        return chr(int(c[1:], 16))
    if c[0] in "01234567":
        return chr(int(c, 8))
    return _ESCAPES.get(c, "\\" + c)


def _refuse(what):
    raise NotImplementedError(f"Viper: {what} inside annotations kept as text are not supported")


class Code:
    """A parsed expression: nested tuples (kind, ...)."""

    def __init__(self, text):
        self.toks, self.i, pos = [], 0, 0
        text = re.sub(r"(?:\s|#[^\n]*)+\Z", "", text) if "'" not in text and '"' not in text else text.rstrip()
        while pos < len(text):
            m = _TOKEN.match(text, pos)
            if m is None:
                raise SyntaxError("invalid syntax")
            kind, s = m.lastgroup, m.group(m.lastgroup)
            self.toks.append(("op" if kind == "name" and s in _WORDS else kind, s))
            pos = m.end()
        self.tree = self.exprs(None)
        if self.i != len(self.toks):
            if self.peek() in ("for", "async"):
                _refuse("comprehensions")
            raise SyntaxError("invalid syntax")

    def peek(self, k=0): return self.toks[self.i + k][1] if self.i + k < len(self.toks) and self.toks[self.i + k][0] == "op" else None

    def take(self, op):
        if self.peek() != op:
            return False
        self.i += 1
        return True

    def need(self, op):
        if not self.take(op):
            if self.peek() in ("for", "async"):
                _refuse("comprehensions")
            if self.peek() == ":=":
                _refuse("':='")
            raise SyntaxError("invalid syntax")

    def name(self):
        if self.i >= len(self.toks) or self.toks[self.i][0] != "name":
            raise SyntaxError("invalid syntax")
        self.i += 1
        return self.toks[self.i - 1][1]

    def exprs(self, end, one=None):
        """One expression, or a tuple when there are commas."""
        one = one or self.item
        items = [one()]
        comma = False
        while self.take(","):
            comma = True
            if self.i >= len(self.toks) or self.peek() == end:
                break
            items.append(one())
        return ("tuple", items) if comma or items[0][0] == "star" else items[0]

    def item(self): return ("star", self.binary(0)) if self.take("*") else self.expr()

    def piece(self):
        """What is between square brackets: an expression, or a slice."""
        if self.peek() == "*":
            return self.item()
        parts = [None if self.peek() == ":" else self.expr()]
        while len(parts) < 3 and self.take(":"):
            parts.append(None if self.peek() in (":", ",", "]") else self.expr())
        return parts[0] if len(parts) == 1 else ("slice", *parts, *[None] * (3 - len(parts)))

    def expr(self):
        if self.take("lambda"):
            return self.function()
        a = self.either()
        if self.take("if"):
            test = self.either()
            self.need("else")
            return "if", test, a, self.expr()
        return a

    def either(self):
        a = self.both()
        while self.take("or"):
            a = "or", a, self.both()
        return a

    def both(self):
        a = self.negated()
        while self.take("and"):
            a = "and", a, self.negated()
        return a

    def negated(self): return ("not", self.negated()) if self.take("not") else self.comparison()

    def comparison(self):
        a, rest = self.binary(0), []
        while (op := self.peek()) in _COMPARE or op == "not" and self.peek(1) == "in":
            self.i += 1
            if op == "not":
                self.i += 1
                op = "not in"
            elif op == "is" and self.take("not"):
                op = "is not"
            rest.append((_COMPARE[op], self.binary(0)))
        return ("compare", a, rest) if rest else a

    def binary(self, level):
        if level == len(_BINARY):
            return self.unary()
        a = self.binary(level + 1)
        while (f := _BINARY[level].get(self.peek())) is not None:
            self.i += 1
            a = "binary", f, a, self.binary(level + 1)
        return a

    def unary(self):
        for op, f in (("-", operator.neg), ("+", operator.pos), ("~", operator.invert)):
            if self.take(op):
                return "unary", f, self.unary()
        a = self.primary()
        return ("binary", operator.pow, a, self.unary()) if self.take("**") else a

    def primary(self):
        a = self.atom()
        while True:
            if self.take("."):
                a = "attr", a, self.name()
            elif self.take("["):
                a = "sub", a, self.exprs("]", self.piece)
                self.need("]")
            elif self.take("("):
                a = self.call(a)
            else:
                return a

    def call(self, f):
        args, named = [], []
        while not self.take(")"):
            if self.take("**"):
                named.append((None, self.expr()))
            elif self.peek(1) == "=" and self.toks[self.i][0] == "name":
                name = self.name()
                self.i += 1
                if any(n == name for n, _ in named):
                    raise SyntaxError(f"keyword argument repeated: {name}")
                named.append((name, self.expr()))
            else:
                if any(n is not None for n, _ in named) and self.peek() != "*":
                    raise SyntaxError("positional argument follows keyword argument")
                args.append(self.item())
            if not self.take(","):
                self.need(")")
                break
        return "call", f, args, named

    def function(self):
        """lambda: (names of the positional ones, how many are only positional, *args, those only by name, **kwargs, defaults, defaults by name, body)"""
        pos, only, star, named, both, defaults, by_name = [], 0, None, [], None, [], []
        after = False
        while not self.take(":"):
            if self.take("**"):
                both = self.name()
            elif self.take("*"):
                after = True
                if self.peek() != ",":
                    star = self.name()
            elif self.take("/"):
                only = len(pos)
            else:
                name = self.name()
                value = self.expr() if self.take("=") else None
                if after:
                    named.append(name)
                    by_name.append(value)
                else:
                    pos.append(name)
                    if value is not None:
                        defaults.append(value)
                    elif defaults:
                        raise SyntaxError("parameter without a default follows parameter with a default")
            if not self.take(","):
                self.need(":")
                break
        return "lambda", pos, only, star, named, both, defaults, by_name, self.expr()

    def atom(self):
        if self.i >= len(self.toks):
            raise SyntaxError("invalid syntax")
        kind, text = self.toks[self.i]
        self.i += 1
        if kind == "name":
            return ("const", {"None": None, "True": True, "False": False}[text]) if text in ("None", "True", "False") else ("name", text)
        if kind == "num":
            t = text.replace("_", "")
            return "const", complex(t) if t[-1] in "jJ" else int(t, 0) if t[:2].lower() in ("0x", "0b", "0o") else float(t) if any(c in t for c in ".eE") else int(t)
        if kind == "str":
            a = self.text(text)
            while self.i < len(self.toks) and self.toks[self.i][0] == "str":      # "a" "b"
                b = self.text(self.toks[self.i][1])
                if isinstance(a, bytes) != isinstance(b, bytes):
                    raise SyntaxError("cannot mix bytes and nonbytes literals")
                a += b
                self.i += 1
            return "const", a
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
        if text == "{":
            return self.braces()
        if text in ("await", "yield"):
            _refuse(f"'{text}'")
        raise SyntaxError("invalid syntax")

    def braces(self):
        items, pairs = [], self.peek() == "}"
        while not self.take("}"):
            if self.take("**"):
                pairs = True
                items.append((None, self.expr()))
            else:
                a = self.item()
                if self.take(":"):
                    pairs = True
                    a = a, self.expr()
                items.append(a)
            if not self.take(","):
                self.need("}")
                break
        return ("dict" if pairs else "set"), items

    def text(self, text):
        q = min(i for i in (text.find("'"), text.find('"')) if i >= 0)
        n = 3 if text[q:q + 3] in ("'''", '"""') and len(text) - q >= 6 else 1
        prefix, body = text[:q].lower(), text[q + n:-n]
        if "f" in prefix:
            _refuse("f-strings")
        if "r" not in prefix:
            body = re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|[0-7]{1,3}|.)" if "b" not in prefix else r"\\(x[0-9a-fA-F]{2}|[0-7]{1,3}|.)", _escape, body, flags=re.S)
        return body.encode("latin-1") if "b" in prefix else body


def parse(text): return Code(text)


def run(code, globalns, localns=None):
    return _evaluate(code.tree, (localns, globalns))


def _function(t, spaces):
    import _viper
    _, pos, only, star, named, both, defaults, by_name, body = t
    names = pos + named + ([star] if star else []) + ([both] if both else [])      # the order of the runtime
    f = _viper.new_function("<lambda>", "<lambda>", tuple(names), len(pos), only, len(named), star is not None, both is not None, 0,
                            tuple([_evaluate(d, spaces) for d in defaults]), [_NO if d is None else _evaluate(d, spaces) for d in by_name], _NO,
                            lambda values: _evaluate(body, (dict(zip(names, values)), *spaces)))
    f.__module__ = (spaces[-1] or {}).get("__name__", "builtins")
    return f


def _evaluate(tree, spaces):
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
            for ns in spaces:
                if ns is not None and t[1] in ns:
                    return ns[t[1]]
            if hasattr(builtins, t[1]):
                return getattr(builtins, t[1])
            raise NameError(f"name {t[1]!r} is not defined", name=t[1])
        if k == "attr":
            return getattr(ev(t[1]), t[2])
        if k == "sub":
            return ev(t[1])[ev(t[2])]
        if k == "binary":
            a = ev(t[2])
            return t[1](a, ev(t[3]))
        if k == "call":
            f, args, named = ev(t[1]), items(t[2]), {}
            for n, v in t[3]:
                if n is not None:
                    named[n] = ev(v)
                else:
                    for n, v in dict(ev(v)).items():
                        if n in named:
                            raise TypeError(f"{getattr(f, '__qualname__', f)}() got multiple values for keyword argument {n!r}")
                        named[n] = v
            return f(*args, **named)
        if k == "tuple":
            return tuple(items(t[1]))
        if k == "list":
            return items(t[1])
        if k == "unary":
            return t[1](ev(t[2]))
        if k == "not":
            return not ev(t[1])
        if k == "and":
            return ev(t[1]) and ev(t[2])
        if k == "or":
            return ev(t[1]) or ev(t[2])
        if k == "if":
            return ev(t[2]) if ev(t[1]) else ev(t[3])
        if k == "compare":
            a, r = ev(t[1]), True
            for op, x in t[2]:
                b = ev(x)
                r = op(a, b)
                if not r:
                    return r
                a = b
            return r
        if k == "slice":
            return slice(*[x and ev(x) for x in t[1:]])
        if k == "set":
            return set(items(t[1]))
        if k == "dict":
            out = {}
            for a, b in t[1]:
                if a is None:
                    out.update(ev(b))
                else:
                    a = ev(a)
                    out[a] = ev(b)
            return out
        return _function(t, spaces)
    # `(*Ts,)[0]` is what typing asks for in place of `*Ts`
    return ev(tree)
