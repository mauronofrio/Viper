print(b"%x\r\n%s\r\n" % (10, b"\xe8abc"), b"%d %5d|%-4d|%05d %c %c" % (1, 2, 3, -4, 65, b"z"), b"%b %a %%" % (bytearray(b"q"), "è"), b"%.2f %s" % (1.5, memoryview(b"mv")), b"%(k)s" % {b"k": b"v"}, b"%.2s|%5s" % (b"abc", b"x"))
class B:
    def __bytes__(self): return b"own"
print(b"%s" % B(), b"a" % ())
for t, a in ((b"%s", "str"), (b"%d", b"x"), (b"%s", 3), (b"%s %s", b"a"), (b"%s", (b"a", b"b"))):
    try: print(t % a)
    except TypeError as e: print(type(e).__name__, e)
b = b"aB1 \xe8z"
print(b.upper(), b.lower(), b.title(), b.capitalize(), b.swapcase(), b.ljust(8), b.rjust(8, b"-"), b.center(9, b"*"), b"-7".zfill(5), b"a\tb".expandtabs(4), b.center(2))
print(b"12".isdigit(), b"".isdigit(), b"\xe8".isalpha(), b"ab".isalpha(), b"a1".isalnum(), b" \t".isspace(), b"AB".isupper(), b"ab1".islower(), b"Ab Cd".istitle(), b"\x80".isascii(), b"a".isascii())
print(b"ab|cd|e".partition(b"|"), b"ab|cd|e".rpartition(b"|"), b"a\nb\r\nc".splitlines(), b"a\nb".splitlines(True), b"xay".removeprefix(b"x"), b"xay".removesuffix(b"y"), b",".join([b"a", bytearray(b"b")]), bytearray(b"ab").ljust(3), type(bytearray(b",").join([b"a", b"b"])).__name__)
