s = "Hello, Wörld! 日本"
print(len(s), s[7:12], s[::-1], s[-2:], s.upper(), s.lower(), s.swapcase(), s.find("W"), s.find("日"), s.encode("utf-8"))
print("a-b-c".split("-", 1), "a b  c ".split(), "a-b-c".rsplit("-", 1), " x ".strip() + "|", "xxaxx".strip("x"), "a\nb\r\nc".splitlines(), "k=v=w".partition("="), "k=v=w".rpartition("="))
print("ab".center(7, "*"), "ab".ljust(5) + "|", "ab".rjust(5), "-5".zfill(4), "abc".replace("b", "XX"), "aaa".replace("a", "b", 2), "".join(["a", "b"]), ",".join(str(i) for i in range(3)))
print("%s %d %5.2f %-5s| %05d %x %r %%" % ("a", 3, 2.5, "b", 42, 255, "q"), "%(a)s" % {"a": 1})
print("{} {0}".replace("{0}", "") .format(1), "{0}{1}{0}".format("a", "b"), "{x:>5}|{y:<5}|{z:^5}".format(x=1, y="b", z=True), "{0[1]} {1.real}".format([1, 2], 5), "{:,}".format(1234567.891), "{{}}".format())
pi = 3.14159265; w = 10
print(f"{pi:.2f} {pi:{w}.3f} {pi:e} {pi:g} {1e10:g} {100:b} {255:#x} {255:#010b} {-5:+d} {5:+d} {5: d} {0.25:.0%} {1234.5:,.2f} {'q':>4} {'q':*^5} {pi!r:>12} {w=} {1_000_000:_}")
print(repr("it's"), repr('say "hi"'), repr("a\tb\\\n\x00é"), str(b"ab\x00\xff"), ascii("é日"))
print("abc" < "abd", "a" * 3, "b" in "abc", "abc".startswith(("x", "a")), "abc".endswith("bc"), "Abc".isalpha(), "12".isdigit(), "a1".isalnum(), " ".isspace(), "Ab".isupper(), "hello world".title(), "x".join("abc"))
print(ord("é"), chr(8364), hex(255), oct(8), bin(5), int("ff", 16), int("0b11", 0), int(" 12 "), int("1_000"), float("1e3"), float("-inf"), float("nan"))
print("tr".translate(str.maketrans("t", "T")), "a,b;c".replace(";", ",").split(","), "abcabc".count("bc"), "abcabc".rfind("b"), "x=1".removeprefix("x="), "f.py".removesuffix(".py"))
print("""multi
line""", 'a' 'b', r"\n", "\u00e9\N{BULLET}")
for ch in "aé日": print(ch, end="|")
print(); print("a", "b", sep="", end="!\n"); print(*[1, 2, 3], sep=", "); print()
b = b"hello"; print(b[0], b[1:3], b.decode(), bytes([65, 66]), b.hex(), list(b"ab"), bytearray(b"xy"), b"a" + b"b", b"l" in b)
print(1.0, 1e16, 1e15, 1.5e-5, 0.0001, 123456789.123, 1e100, 5e-324, 1.7976931348623157e308, -0.0, 0.1 + 0.2, 1/3, 100.0, 2.5e20, 1e22)
print("é".encode("latin-1"), "abc".encode(), "Straße".upper(), "ÀÉ".lower(), "ß".casefold())
t = ("a", 1.0, None, True, [1, {"k": (1,)}], {1}, set(), frozenset([2]), range(3), ...)
print(t); print(str(t) == repr(t)); print([1, 2, 3].__len__(), "x".__add__("y"))
class Ob:
    def __str__(self): return "ob"
print("%s|%r" % (ValueError("v"), KeyError("k")), "%s" % ValueError("solo"), "%s" % Ob(), "%s %s" % ("a", Ob()), "%(k)s" % {"k": Ob()})
