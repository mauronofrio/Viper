# int() of texts: digits, signs, spaces, underscores, the edges of 18 and 19 digits, subclasses, other scripts
class S(str): pass
class I(str):
    def __int__(self): return 42
WORDS = ["0", "-0", "+0", "00", "007", "-7", "+7", "", "+", "-", "+-1", "--1", " 5", "5 ", "\t-5\n", "- 5", "1_000", "_1", "1_", "1__0", "0x10", "1.0", "1e3", "٣٤", "１２", "5\0", "\x005", "5\u00a0", "é", "/", ":", "1/", "1:"]
for n in (17, 18, 19, 20, 25):
    WORDS += ["9" * n, "-" + "9" * n, "+" + "1" * n, "0" * n + "7"]
WORDS += ["9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809"]
for w in WORDS:
    for v in (w, S(w), I(w), w.encode()):
        try:
            r = int(v); print(ascii(v), r, type(r).__name__, r + 1)
        except Exception as e:
            print(ascii(v), type(e).__name__, ascii(str(e)))
    for b in (0, 2, 10, 16, 36):
        try: print(b, int(w, b), end="; ")
        except Exception as e: print(b, type(e).__name__, end="; ")
    print()
print(sum(int(str(i)) for i in range(-5000, 5000)), [int(x) for x in "1 -2 +3 004".split()], list(map(int, "12,-34,56".split(","))))
