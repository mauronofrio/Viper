import re
print(re.findall(r"\d+", "a1 b22 c333"), re.sub(r"(\w+) (\w+)", r"\2 \1", "hello world foo bar"), re.split(r"[,;]\s*", "a, b;c,d"), re.split(r"(-)", "a-b-c", maxsplit=1))
m = re.match(r"(?P<y>\d{4})-(?P<m>\d\d)", "2024-05-06"); print(m, m.group("y"), m.groups(), m.groupdict(), m.span("m"), m[2], m.end(), m.lastgroup)
print(re.search("x", "abc"), re.fullmatch(r"a+b*", "aaabb").group(), re.fullmatch("a", "ab"), bool(re.search(r"^b", "a\nb", re.M)), re.findall("(?i)AB", "ab Ab"), re.sub("a", lambda m: m.group().upper(), "banana", count=2))
print(re.findall(r"(a)(b)?", "ab a"), [x.span() for x in re.finditer("a*", "baac")], re.sub("x*", "-", "abxd"), re.sub("", "-", "ab"))
print(re.findall(r"<(.+?)>", "<a><b>"), re.findall(r"<(.+)>", "<a><b>"), re.search(r"(?<=\$)\d+(?!\d|%)", "5 $42").group(), re.search(r"(?<!a)b", "abcb").span(), re.match(r"(\w)\1", "aab").group(), re.match(r"(?:ab|a)(?:bc)?$", "abc").group())
print(re.escape("a.b*c d"), re.match(r"(a|ab)(c|bcd)(d*)", "abcd").groups(), re.match(r"((a)|b)*", "aba").groups(), re.match(r"(?:(a)|b)*", "ab").groups(), re.search(r"\bfoo\b", "a foo b").start(), re.findall(r"[^\W\d_]+", "però a1_b"))
p = re.compile(r"""(\d+) # num
 \s* ([a-z]+)""", re.X); print(p.findall("12 ab 3c"), p.groups, p.search("zz 5 q", 3).group(2))
for bad in ["(", "a**", "[a", "*a", r"\1", "(?P<n>a)(?P<n>b)", "a)"]:
    try: re.compile(bad)
    except re.error as e: print("error")
print(len(re.match(r"(a|b)*", "ab" * 20000).group()), re.match(r"(x+x+)+y", "x" * 18), re.match(r"a{2,3}?", "aaaa").group(), re.match(r"a{,2}", "aaa").group(), re.findall(r"\s", "a b\tc"), re.search("É", "é", re.I) is not None)
email = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.]+$"); print([bool(email.match(x)) for x in ("a@b.it", "x@y", "a.b+c@d-e.co.uk")], re.subn("a", "b", "aaa"), re.match("(a)?(b)?", "b").groups("-"), re.sub(r"(?P<q>a)", r"[\g<q>\g<1>]", "a"))
print(re.findall(r"(?>a+)b", "aab ab"), re.match(r"(?>a+)ab", "aaab"), re.match(r"a++b", "aaab").group(), re.match(r"(?s:(?>.*?x).*)\Z", "aaxb") is not None, re.match(r"(?:ab)*+c", "ababc").group())
print(re.findall(r"[\041-\071\073-\176]+", "ab:c d"), re.findall(r"\101\x42\0?", "AB"), re.findall(r"[\1\060]", "0\x01"), re.sub(r"(a)(b)", r"\2\1\060", "ab"))
print(re.findall(b"[\x80-\xff]+", b"a\xe8\xffz\x80"), re.split(b"\xe8", b"x\xe8y"), re.sub(b"\xff", b"-\xfe", b"\xff1"), re.match(rb"(\w+)\W", b"ab\xe8").span(1), re.search(b"z", b"\xe8\xe8z").start())
print(re.escape(b"a.b\xff"), re.compile(b"(?P<x>a)").sub(rb"[\g<x>]", b"xax"), re.compile(b"a").flags, re.compile("a").flags, re.findall(b"(a)|b", b"ab"))
for p, s in ((b"a", "a"), ("a", b"a")):
    try: re.search(p, s)
    except TypeError as e: print(e)
