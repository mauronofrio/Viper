"""Plural rules of message catalogs: an expression in `n` becomes a function, without exec()."""
import operator
import re

_OPS = [{"==": operator.eq, "!=": operator.ne, "<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge},
        {"+": operator.add, "-": operator.sub}, {"*": operator.mul, "//": operator.floordiv, "%": operator.mod}]


class _Parser:
    def __init__(self, text):
        self.t, self.i = re.findall(r"\d+|\w+|//|[=!<>]=|[-+*%<>()]", text) + [""], 0

    def eat(self, *words):
        if self.t[self.i] in words:
            self.i += 1
            return self.t[self.i - 1]
        return None

    def cond(self):
        a = self.either()
        if self.eat("if"):
            c = self.either()
            self.eat("else")
            b = self.cond()
            return lambda n: a(n) if c(n) else b(n)
        return a

    def either(self):
        a = self.both()
        while self.eat("or"):
            a = (lambda a, b: lambda n: a(n) or b(n))(a, self.both())
        return a

    def both(self):
        a = self.negation()
        while self.eat("and"):
            a = (lambda a, b: lambda n: a(n) and b(n))(a, self.negation())
        return a

    def negation(self):
        if self.eat("not"):
            a = self.negation()
            return lambda n: not a(n)
        return self.binary(0)

    def binary(self, level):
        if level == len(_OPS):
            return self.atom()
        a = self.binary(level + 1)
        while op := self.eat(*_OPS[level]):
            a = (lambda f, a, b: lambda n: f(a(n), b(n)))(_OPS[level][op], a, self.binary(level + 1))
        return a

    def atom(self):
        if self.eat("("):
            a = self.cond()
            self.eat(")")
            return a
        if self.eat("n"):
            return lambda n: n
        v = int(self.t[self.i])
        self.i += 1
        return lambda n: v


def compile_rule(text, as_int):
    f = _Parser(text).cond()
    return lambda n: int(f(n if isinstance(n, int) else as_int(n)))
