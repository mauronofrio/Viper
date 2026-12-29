"""Tables of str.translate that are not dicts, and tables of the wrong size."""
from collections import defaultdict


def t(f):
    try:
        print(repr(f()))
    except Exception as e:
        print(type(e).__name__, e)


class Upper:
    def __getitem__(self, c):
        if c == 98:
            raise KeyError(c)
        return chr(c).upper() if c != 99 else None


class Broken:
    def __getitem__(self, c):
        raise ZeroDivisionError("table")


class Vowels(dict):
    def __missing__(self, c):
        return "-"


t(lambda: "abcab".translate(b"a"))
t(lambda: "\0\1\2".translate(["x", None, 65]))
t(lambda: "abcab".translate(Upper()))
t(lambda: "abc".translate(Broken()))
t(lambda: "abcde".translate(Vowels({97: "a", 101: 69})))
t(lambda: "abc".translate(defaultdict(lambda: "?", {97: "z"})))
t(lambda: "abc".translate({97: -1}))
t(lambda: "abc".translate({97: 0x110000}))
t(lambda: "abc".translate({97: 1.5}))
t(lambda: b"abc".translate(b"short"))
t(lambda: b"abc".translate(bytes(range(256)), b"b"))
t(lambda: b"abc".translate(None, b"a"))
