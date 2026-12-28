"""Every character, compared with CPython through a checksum for each property."""
import re, zlib

ALL = [chr(c) for c in range(0x110000) if not 0xD800 <= c < 0xE000]


def crc(f):
    n, total = 0, 0
    for i in range(0, len(ALL), 4096):
        part = [f(c) for c in ALL[i:i + 4096]]
        n = zlib.crc32("".join([x if type(x) is str else "01"[x] for x in part]).encode(), n)
        if part and type(part[0]) is bool:
            total += sum(part)
    return total, n


for name in ("isalpha", "isdigit", "isdecimal", "isnumeric", "isalnum", "isspace", "isupper", "islower", "isidentifier", "isprintable", "istitle", "upper", "lower", "title", "casefold", "swapcase", "capitalize"):
    print(name, crc(getattr(str, name)))
text = "".join(ALL)
for p in (r"\d", r"\w", r"\s", r"[^\W\d_]"):
    found = re.findall(p, text)
    print(p, len(found), zlib.crc32("".join(found).encode()))
print(len(text.split()), len(text.splitlines()), [s.strip() == "" for s in ("\u2003", "\x1c", "\u200b")])
print("ΟΔΥΣΣΕΥΣ ΑΣ. Σ".lower(), "ß ŉ ﬁ".upper(), "ǆungla ß".title(), "İ".lower().encode(), "ΌΣΟΣ".swapcase(), "ﬁn".capitalize(), "Straße".casefold(), "they're ǅ".istitle())
print(re.findall(r"(?i)[а-я]+", "Привет МИР"), re.sub(r"(?i)é", "e", "ÉéE"), re.split(r"\W+", "naïve, 東京 ٣٤!"))
print("a\vb\fc\x1cd\x85e\u2028f\u2029g\r\nh£â".splitlines(), "x\u2028y\x85".splitlines(True), b"a\vb\nc".splitlines(), "à\u2003è  ì".split(), "東 京".split())
