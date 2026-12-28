# the matching engine: long texts, backtracking, captures, bytes, positions, errors
import re

# long texts need no deep recursion
n = 200000
print(re.fullmatch(r"(?:a|b)*", "ab" * n).end(), re.match(r"(a|b)*c", "ab" * n), re.match(r"(?:(\w)(\d)?)*", "a1b" * n).groups())
print(len(re.sub(r"(?:x|y)+?z", "-", "xyz" * n)), re.match(r'"(?:[^"\\]|\\.)*"', '"' + 'a\\"' * n + '"').end())

CASES = [
    (r"(a+)(a+)$", "aaaa"), (r"(a|ab)(c|bcd)(d*)", "abcd"), (r"(?:(a)|b)*", "ab"), (r"(?:(a)|(b)|(c))+", "abcab"), (r"(a*)*", "aab"), (r"(a*)+", "b"),
    (r"(a?)*?b", "aab"), (r"(?:a{2,3}?){2}", "aaaaaa"), (r"((a)|(b)){2,}?c", "ababc"), (r"(\w+?)(\d*)\b", "abc123 x"), (r"(.*)(\d+)", "ab123"),
    (r"(.*?)(\d+)", "ab123"), (r"(?=(\w+))\1:", "abc:"), (r"(?=(a+))a*b\1", "baaabac"), (r"(?!(a)b)a", "ac"), (r"(?<=(a))b", "ab"), (r"(?<!a)b", "ab b"),
    (r"(?>a+)ab", "aaab"), (r"(?>a+)b", "aaab"), (r"a++b", "aab"), (r"a*+a", "aaa"), (r"(?:ab)?+ab", "ab"), (r"(a)?(?(1)b|c)", "ab"), (r"(a)?(?(1)b|c)", "c"),
    (r"(?P<q>['\"]).*?(?P=q)", "x 'a\"b' y"), (r"(?i)straße|É", "STRAßE é"), (r"(?ia:É)", "é"), (r"(?i)[à-ü]+", "ÀÉx"), (r"(?i)[^a]b", "Ab xB"), (r"[^\W\d]+", "12ab_é3"),
    (r"^b", "a\nb"), (r"(?m)^b$", "a\nb\nc"), (r"a$", "a\n"), (r"a\Z", "a\n"), (r"\bfoo\b", "a foo."), (r"\B", ""), (r"\b", ""), (r"\Bb", "ab"), (r"(?s).+", "a\nb"), (r".+", "a\nb"),
    (r"(a)()", "a"), (r"((a)(b))", "ab"), (r"(?=(a))", "a"), (r"(a)|(b)", "b"), (r"(x)?(y)?z", "z"), (r"(?x) a  # comment" "\n b", "ab"), (r"\d+(?:\.\d+)?|[a-z]+|\S", "+3.14"),
    (r"(?:(?:a|b)+,)*c", "ab,ba,c"), (r"((?:a|b)*?)(b+)$", "aabbb"), (r"[]a]+", "]a"), (r"[^]a]+", "]ab"), (r"[a\-z]+", "a-z"), (r"\x41\u00e9", "Aé"), (r"(|a)+", "aa"), (r"(?:|a)+b", "ab"),
    (r"(ab|a)(bc|c)?$", "abc"), (r"x{0}y", "xy"), (r"(?:x{2}){0,2}y", "xxxxxy"), (r"😀+", "a😀😀"), (r"(\S)(?<=é)", "aé"), (r"(\s*?){1,2}[^a]\B", " ba"), (r"(a|1?){1,2}?1", "11"),
]
for p, t in CASES:
    m = re.search(p, t)
    print(p, "->", m and (m.span(), m.groups(), m.lastindex, m.regs), re.findall(p, t), re.split(p, t))

print([m.span() for m in re.finditer(r"x*", "axbxxc")], re.sub("x*", "-", "abxd"), re.sub(r"\b", "|", "ab cd"), re.split(r"(?=b)", "abab"), re.split(r"(,)|;", "a,b;c", maxsplit=1))
p = re.compile(r"^b|b$|\bc"); print(p.search("abcb", 1), p.search("abcb", 1, 2), p.match("xb", 1), p.findall("b c b", 1, 4), p.search("abc", 9), p.search("bc", -3))
print(re.subn(r"(?P<a>\w)(\d)?", r"<\g<a>\2\g<0>>", "a1b", count=1), re.sub("a", lambda m: m.group().upper() * 2, "banana", 2), re.sub("(é)(x)?", r"[\1\2]", "aébéx😀é"))

m = re.compile('a?').match('', 5, 9); print(m, m.pos, m.endpos, re.compile('').findall('ab', 7), re.compile('').search('ab', 2, 1))

# bytes: every byte is a character, only ASCII letters have a case
b = bytes(range(250, 256)) + b"abC\xc0\xe0"
print(re.findall(rb"[\xfa-\xfc]|\w+", b), re.findall(rb"(?i)c|\xc0", b), re.sub(rb"[^a-z]", rb"<\g<0>>", b), re.split(rb"b", bytearray(b)), re.search(rb"(\xff)(z)?", memoryview(b)).groups(b"none"))
m = re.match(b"a(.)", bytearray(b"ab")); print(m.group(), m[1], m.string, m.expand(rb"\1-"), re.fullmatch(rb"", b""))


class T(str):
    def __getitem__(self, i): return "never"


print(re.findall("a.", T("abac")), re.match("(a)b", T("ab")).group(1), re.sub("a", "o", T("abac")), re.split("b", T("abac")), type(re.match("a", T("a")).string).__name__)
for p in ("(a", "a)", "[a", "a**", "*a", r"\q", "(?P<1>a)", "(?P<n>a)(?P<n>b)", r"\2", "a{3,1}", "(?<=a+)b", "[b-a]", "(?z)", "x\ny(", r"(?P=no)", "(?P<n", "a(?i)b", r"\b+", "^*", "(?P<>a)"):
    try:
        re.compile(p)
    except re.error as e:
        print(repr(p), type(e).__name__, isinstance(e, re.PatternError), e.pos is not None, e.pattern == p, getattr(e, "lineno", 0), str(e).startswith(e.msg))
for f in (lambda: re.search("a", b"a"), lambda: re.search(b"a", "a"), lambda: re.search("a", 3), lambda: re.match("a", "a").group(1), lambda: re.match("a", "a").group("x")):
    try:
        f()
    except (TypeError, IndexError) as e:
        print(type(e).__name__, e)
