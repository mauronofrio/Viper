"""str() of an object of a class made on str, bytes or a number with a __repr__ of its own, and of a class whose metaclass has __str__."""


class Name(str):
    def __new__(cls, value):
        try:
            return str.__new__(cls, value)
        except UnicodeDecodeError:
            return str.__new__(cls, value, "utf-8")

    def __repr__(self): return f"Name({super().__repr__()})"


class Low(Name):
    def __repr__(self): return f"Low({super().__repr__()})"


class Meta(type):
    def __str__(cls): return str(cls.NS)
    def __repr__(cls): return f"Meta({str(cls.NS)!r})"


class Terms(metaclass=Meta):
    NS: Name = Name("http://a/#")


class Count(int):
    def __repr__(self): return f"Count({super().__repr__()})"


class Raw(bytes):
    def __repr__(self): return f"Raw({super().__repr__()})"


class Ratio(float):
    def __repr__(self): return f"Ratio({super().__repr__()})"


n = Name("x'y")
for v in (n, Low("z"), Terms, Count(4), Raw(b"q"), Ratio(1.5)):
    print(str(v), repr(v), f"{v}", f"{v!r}", "%s %r" % (v, v), [v], "{}".format(v))
print(type(str(n)) is str, type(str(Terms)) is str, n + "!", "".join([n, n]), str.__str__(n), str.__repr__(n), n.__str__(), Name(n), Name(str(Terms)), Name(Terms))
