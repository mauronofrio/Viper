"""Match and Pattern objects: every method, with right and wrong arguments."""
import copy
import re


def t(f, *a, **k):
    try:
        print(repr(f(*a, **k)))
    except Exception as e:
        print(type(e).__name__, e)


class Text(str):
    pass


P = re.compile(r"(?P<n>\d+)-(\w+)(-x)?")
m = P.match("123-abc")
for a in ((), (0,), (1,), (2,), (3,), ("n",), (1, 2), ("n", 0, 3), (4,), (-1,), ("z",), (True,), (1.5,), (None,), (Text("n"),)):
    t(m.group, *a)
    if len(a) < 2:
        t(m.start, *a); t(m.end, *a); t(m.span, *a)
print(m.groups(), m.groups("-"), m.groups(default=0), m.groupdict(), m.groupdict("d"), m[0], m["n"], m[3], m.lastindex, m.lastgroup, m.regs, m.re is P, m.string, m.pos, m.endpos, m.expand(r"\2-\g<n>"))
t(lambda: m[4]); t(lambda: m["q"]); print(m, bool(m), copy.copy(m) is m)
print(P.match("x123-abc"), P.match("x123-abc", 1), P.match("x123-abc", 1, 7), P.match("x123-abc", pos=1, endpos=6), P.search("x123-abc"), P.fullmatch("123-abc"), P.fullmatch("123-abc "), P.search("123-abc", -5, 100))
print(P.search("x1-a", 1).span(), P.search("x1-a", 5), P.search(string="1-a").pos, P.match("1-a", 0, 2), P.search("1-a", 2, 1))
for s in (b"1-a", 5, None, ["1"], bytearray(b"1-a")):
    t(P.match, s); t(P.search, s); t(P.findall, s); t(P.sub, "", s)
B = re.compile(rb"(a)(b)?")
print(B.match(b"ab").groups(), B.match(b"ac").groups(), B.search(bytearray(b"xab")).group(), type(B.search(bytearray(b"xab")).group(1)), B.search(memoryview(b"xab")).group(1, 2)); t(B.match, "ab")
u = re.compile("\u00e9(.)").search("ca\u00e9\u20acx"); print(u.span(), u.group(1), u.groups(), u.start(1))
x = P.match(Text("1-a")); print(type(x.string).__name__, type(x.group()).__name__, x.group(2))
print(re.match("a", "ab"), re.match("A", "ab", re.I), re.match("A", "ab"), re.match(b"a", b"ab"), re.search("b", "ab"), re.fullmatch("a", "ab"), re.match(P, "1-b").group(2), re.sub("a", "b", "banana"), re.sub("a", r"\\", "ban"), re.sub("(a)", r"<\1>", "ban", count=1))
t(re.match, 5, "a"); t(re.match, "(", "a"); t(re.match, "a"); t(re.match, P, "a", re.I); t(re.match, ["a"], "a"); t(re.sub, "a", 5, "a"); t(re.sub, "a", b"b", "a"); t(re.sub, "a", b"b", "b"); t(re.sub, b"a", "b", b"c"); t(re.sub, b"a", "b", b"a"); t(re.sub, "a", None, "b"); t(re.sub, b"a", b"b", b"banana"); t(re.subn, "a", lambda m: m.group().upper(), "banana")
print([m.group() for m in re.finditer("a*", "baac")], re.split("(-)", "a-b"), re.findall("(a)(b)?", "aba"), [m.span() for m in P.finditer("1-a 2-b")])
t(P.match, "1-a", "x")

several = re.match(rb"(?P<name>\w+): (?P<value>\d+)?(x)?", b"Host: ")
print(several.group("name", "value"), several.group(0, 1, "value", 3), several.group(1), several.group("name", 0))
for groups in ((1, "none"), (1, 9), ("name", None), (True, 1), (-1, 1)):
    try: print(several.group(*groups))
    except IndexError as e: print("IndexError", e)
