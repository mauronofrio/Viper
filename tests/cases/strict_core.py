# What the core of the language must refuse, and limits that must not give a wrong answer in silence.
import math, sys


def show(name, f, *a):
    try:
        r = f(*a)
    except Exception as e:
        r = f"{type(e).__name__}: {e}"
    print(name, "->", r)


def kind(name, f, *a):          # only the type of the error: the words are not the same
    try:
        r = f(*a)
    except Exception as e:
        r = type(e).__name__
    print(name, "->", r)


# ranges beyond 64 bits
B = 2 ** 64
r = range(B, B + 10, 3)
print(list(r), len(r), r, r[1], r[-1], r[1:], r[::-1], B + 3 in r, B + 4 in r, r.index(B + 6), r.count(B + 9), list(reversed(r)), bool(r), r.start, r.stop, r.step)
print([i for i in range(10 ** 20, 10 ** 20 - 5, -2)], [i for i in range(2 ** 63 - 2, 2 ** 63 + 2)], hash(r) == hash(range(B, B + 11, 3)), r == range(B, B + 11, 3), r == range(3))
huge = range(10 ** 20)
kind("len", lambda: len(huge))
print(huge[10 ** 19], huge[-1], 10 ** 19 in huge, -1 in huge, next(iter(huge)), -1 in range(-2 ** 63, 2 ** 63 - 1), bool(huge), huge == range(10 ** 20), range(-2 ** 63, 2 ** 63 - 1)[5])
kind("index", lambda: huge[10 ** 20])
kind("list index", lambda: [1][10 ** 20])
kind("list pop", lambda: [1].pop(10 ** 20))
kind("bytes", lambda: bytes(10 ** 20))
print([1, 2, 3][-10 ** 20:10 ** 20], "abc".find("c", -10 ** 30, 10 ** 30), [1, 2].index(2, -10 ** 30, 10 ** 30), 5 >> 10 ** 30, -5 >> 10 ** 30, (10 ** 30) >> 10 ** 30)

# memory that is not there
for name, f in {"str": lambda: "a" * 10 ** 18, "list": lambda: [0] * 10 ** 17, "bytes": lambda: bytes(10 ** 17), "shift": lambda: 1 << 10 ** 15,
                "ljust": lambda: "a".ljust(10 ** 17), "ljust2": lambda: "a".ljust(10 ** 17, "é"), "zfill": lambda: "1".zfill(10 ** 17), "format": lambda: format(1, "100000000000000000d"),
                "bytearray": lambda: bytearray(10 ** 17), "tuple": lambda: (1, 2) * 10 ** 17}.items():
    try:
        f(); print(name, "done")
    except MemoryError as e:
        print(name, "MemoryError", e.args)
kind("format width", lambda: format(1, "99999999999999999999d"))

# bytes
show("fromhex", bytes.fromhex, "zz"); show("fromhex", bytes.fromhex, "0g"); show("fromhex", bytes.fromhex, "abc"); show("fromhex", bytes.fromhex, " 01 0203\n"); kind("fromhex", bytes.fromhex, "+1"); show("fromhex", bytearray.fromhex, "0A")
print(b"abcde".hex(":"), b"abcde".hex(" ", 2), b"abcde".hex("-", -2), bytearray(b"ab").hex(b"."), b"".hex(":"), b"abc".hex(":", 0), memoryview(b"abc").hex())
kind("hex", lambda: b"ab".hex("::")); kind("hex", lambda: b"ab".hex("é"))
b = bytearray(b"ab")
for f in (lambda: b.append(256), lambda: b.append(-1), lambda: b.append("a"), lambda: b.insert(0, 256), lambda: b.remove(300), lambda: "a" in b, lambda: 256 in b, lambda: b"b" in b, lambda: b.extend([1, 300]), lambda: b.append(255), lambda: bytes(-1), lambda: bytes("a" + ""), lambda: b.find(256), lambda: b.count("a")):
    kind("bytearray", f)
print(b)

# numbers
kind("isqrt", math.isqrt, 16.0); kind("isqrt", math.isqrt, math.inf); print(math.isqrt(10 ** 40), math.isqrt(0), math.isqrt(True))
print(pow(2, -1, -7), pow(3, 5, -7), pow(-3, 5, 7), pow(5, 0, 1), pow(2, 3, -1), pow(0, 0, -5))
kind("pow", lambda: pow(2.0, 3, 5)); kind("pow", lambda: pow(2, 3, 5.0)); kind("pow", lambda: pow(2, -1, 4))
for t, base in (("010", 0), ("zz", 99), ("1", 1), ("0", 0), ("000", 0), ("0_0", 0), ("0x1f", 0), ("0b2", 0), ("z", 36), ("12", -2), ("0x_f", 16), ("1__0", 10)):
    kind(f"int {t!r} {base}", lambda: int(t, base))
print((-2 ** 63) << int("1"), (-2 ** 63) >> 1, -(-2 ** 63), abs(-2 ** 63), -2 ** 63 // -1)

# formats
nan, inf = math.nan, math.inf
for v, s in ((5, "<05"), (5, "05"), (5, "*<05"), (-5, "^06"), ("a", "05"), ("a", ">05"), (inf, "F"), (nan, "E"), (-inf, "G"), (inf, "010,"), (nan, "08"), (255, "010_x"), (255, "#010_x"), (1234567, "012,"), (1234567, "012_"),
             (-0.0, "z.1f"), (-0.001, "z.1f"), (-1.5, "z.1f"), (0.0, "+z.1f"), (5, "z"), (255, "#,x"), (5, ",_"), ("a", ","), (5, ",n"), (5, "+c"), (65, "#c"), (-5, "c"), (65, "c"), (2 ** 40, "c"), (1.5, ",.3f"), (12345.678, "015,.2f"), (True, "d"), (3.0, "010.1f"), (5, "=+6d"), (5, ".3d"), (1.5, "d"), (3, ".2%")):
    show(f"format({v!r}, {s!r})", format, v, s)
print("%05d|%-5d|%+.1f|%F|%5s" % (-3, 4, 2.25, inf, "é"))
