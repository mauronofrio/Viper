import copy
import locale
import pickle
import re
import warnings

warnings.simplefilter("always")
locale.setlocale(locale.LC_ALL, "C")


def show(f, *a, **k):
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            r = f(*a, **k)
    except Exception as e:
        print(type(e).__name__, e, getattr(e, "pos", None), getattr(e, "lineno", None), getattr(e, "colno", None))
        return None
    for x in w:
        print("  warning:", x.category.__name__, x.message)
    return r


def m(p, s, flags=0):
    c = show(re.compile, p, flags)
    if c is None:
        return
    r = c.search(s)
    print(ascii(p), c.flags, c.groups, dict(c.groupindex), None if r is None else ascii((r.span(), r.groups(), r.lastindex, r.lastgroup, r.regs)))


# case
for p, s in (("\u212a", "k"), ("k", "\u212a"), ("[a-z]", "\u212a"), ("[^a-z]", "\u017f"), ("\u0345", "\u03b9"), ("\u0390", "\u1fd3"), ("[\u0390-\u0391]", "\u1fd3"), ("\ufb05", "\ufb06"), ("I", "\u0131"),
             ("\u0130", "i"), ("[\u0400-\u040f]", "\u0451"), ("\u1e9e", "\xdf"), ("(?a:k)", "\u212a"), ("(?a:[k])K", "k\u212a"), ("(\u212a)\\1", "kK")):
    m(p, s, re.I)
m(b"[a-z]\xe9", b"Q\xc9", re.I)
m(b"[\xc0-\xe0]", b"\xe5", re.I | re.L)
# flags of a part
for p, s in (("(?i:a)b", "Ab"), ("(?i:a)b", "AB"), ("a(?-i:b)", "ab"), ("(?s:.)\\n.", "\n\n\n"), ("(?i)(?-i:a)b", "aB"), ("(?a:\\w)\\w", "a\xe9"), ("(?u:\\w)", "\xe9"), ("(?x: a b # c\n)d", "abd"),
             ("(?m)^b$", "a\nb\nc"), ("(?ms-i:^b.)", "a\nb\n"), ("(?i-s:A.)", "ab"), (" (?x) a", " a"), ("a(?i)b", "ab"), ("(?au)a", "a"), ("(?a)(?u:x)", "x"), ("(?-u:a)", "a"), ("(?a-i:a)", "a"),
             ("(?i-i:a)", "a"), ("(?L)a", "a"), ("(?z)", ""), ("(?i", ""), ("(?i-", ""), ("(?-", ""), ("(?i:", ""), ("(?-:a)", "a")):
    m(p, s)
m("(?x)a b\\ c[ ]#z", "ab c ")
m("a b", "ab", re.X)
m("a", "a", re.A | re.U)
m("a", "a", re.L)
m(b"a", b"a", re.U)
# groups, references, conditions, looking around
for p, s in (("(?<=a(b))c", "abc"), ("(?<=(a)\\1)c", "aac"), ("(?<=a|bc)d", "d"), ("(?<!ab)c", "xc"), ("(?<=(?P<n>a))(?P=n)", "aa"), ("(a)?(?(1)b|c)", "ab"), ("(a)?(?(1)b|c)", "c"), ("(a)?(?(1)b)", "x"),
             ("(?P<q>a)?(?(q)b|c)", "ab"), ("(?(1)a|b)", "b"), ("(a)(?(1)b|c|d)", ""), ("(?(z)a)", ""), ("(?(0)a)", ""), ("(?(-1)a)", ""), ("(?()a)", ""), ("(a)(?(1", ""), ("(a\\1)", ""), ("(?P<a>x)(?P<a>y)", ""),
             ("(?P<1a>x)", ""), ("(?P<>x)", ""), ("(?P<a", ""), ("(?P<\xe9>x)", "x"), ("(?P=a)", ""), ("(?P=", ""), ("(?P>a)", ""), ("(?P", ""), ("(?", ""), ("(?<", ""), ("(?<a", ""), ("(?#", ""), ("(?#a)b", "b"),
             ("(?>a*)a", "aa"), ("a*+a", "aa"), ("a++b", "aab"), ("a?+a", "a"), ("(?:ab)++c", "ababc"), ("(?:a|ab){1,2}+c", "aabc"), ("a{1,2}+a", "aa"), ("a{2}{3}", ""), ("a**", ""), ("a+*", ""), ("^*", "a"),
             ("(?:^)*a", "a"), ("$?a", ""), ("\\b+", ""), ("(?=a)*b", "b"), ("(?=(a))a\\1", "aa"), ("(?!(a))b", "b"), ("x{,3}y", "xxy"), ("x{,}y", "xxy"), ("x{2,1}", ""), ("x{a}", "x{a}"), ("x{1", "x{1"), ("{1}", "{1}"),
             ("x{99999999999}", ""), ("(", ""), (")", ""), ("a)", ""), ("[", ""), ("[]", ""), ("[^]", ""), ("[]a]+", "]a"), ("[a-", ""), ("[b-a]", ""), ("[\\w-a]", ""), ("[a-\\d]", ""), ("[a-\\-]", ""), ("[-a]+", "a-"),
             ("[a-]+", "a-"), ("[[a]", "["), ("[a--b]", "a"), ("[a||b]", "a"), ("[a&&b]", "a"), ("[a~~b]", "a"), ("[\\", ""), ("[\\q]", ""), ("[\\b]", "\b"), ("[\\400]", ""), ("[\\8]", "")):
    m(p, s)
# escapes
for p, s in (("\\x4", ""), ("\\x41\\u0042\\U00000043", "ABC"), ("\\u12", ""), ("\\U0011ffff", ""), ("\\N{EM DASH}", "\u2014"), ("[\\N{EM DASH}]", "\u2014"), ("\\N{NOPE}", ""), ("\\N", ""), ("\\N{", ""), ("\\0", "\0"),
             ("\\01\\001", "\1\1"), ("\\141", "a"), ("\\400", ""), ("\\1", ""), ("\\18", ""), ("(a)\\11", ""), ("(a)\\1b", "aab"), ("\\", ""), ("\\y", ""), ("\\-\\ \\_", "- _"), ("\\Z\\A", ""), ("\\a\\f\\v\\r\\t", "\a\f\v\r\t"),
             ("\\d\\D\\s\\S", "\u0661x\u2003y"), ("\\b\\w+\\b", " \xe9t\xe9 "), ("\\Ba", "ba"), ("a\n(b", "")):
    m(p, s)
m(b"\\u0041", b"")
m(b"\\N{DASH}", b"")
m(b"\\xe9\\d", b"\xe91")
# repr
for p in (re.compile("a" * 300), re.compile("a", re.I | re.S | re.X), re.compile("a", 0x123000), re.compile(b"a", re.L), re.compile("a", re.A | re.M), re.compile("(?i)'\"")):
    print(repr(p), p.flags)
print(repr(re.I), str(re.I), re.I | re.X, repr(re.RegexFlag(0)), re.RegexFlag(0x1002), ~re.I, re.DEBUG, re.T if hasattr(re, "T") else None)
print(re.match("a" * 100, "a" * 100), type(re.compile("")), type(re.match("", "")), re.Pattern.__name__, re.Pattern.__module__)
# templates
for t in ("\\1", "\\g<1>", "\\g<n>", "\\g<x>", "\\g<", "\\g", "\\g<>", "\\g<1a>", "\\g<-1>", "\\g<99>", "\\3", "\\400", "\\377", "\\07", "\\0", "\\n\\t", "\\q", "\\", "\\.", "\\g<\xe9>", "x\\2y"):
    r = show(re.sub, "(?P<n>a)|(b)", t, "xaby")
    if r is not None:
        print(ascii(t), ascii(r))
print(re.sub(b"(a)", b"[\\1\\g<1>]", b"xay"), re.subn("a", "", ""), re.sub("a", lambda x: None, "bab"), re.sub("x*", "-", "abxd"))
for a in (("a", 5, "a"), ("a", b"x", "bab"), (b"a", "x", b"bab"), (b"a", "x", b"b"), ("a", "x", 5), ("a", "x", b"a"), (b"a", b"x", "a"), ("a", lambda x: 5, "ba")):
    r = show(re.sub, *a)
    if r is not None:
        print(r)
print(show(re.sub, "a", "b", "aaa", 1), show(re.split, "a", "bab", 1), show(re.subn, "a", "b", "aaa", 1, re.I))
for a, k in ((("a", "b", "c", 1), {"count": 1}), (("a", "b", "c", 1, 2, 3), {}), (("a", "b", "c", 1, 2), {"flags": 1})):
    show(re.sub, *a, **k)
print(re.escape("a.b\n-\xe9"), re.escape(b"a.b\xe9"))
# methods
p = re.compile("(?P<w>\\w)(\\d)?")
s = p.scanner("a1 b!")
print(s.search(), s.match(), s.search(), s.search(), s.search(), s.pattern is p)
x = p.match("a1")
print(x["w"], x[2], x.group(1, "w", 2), x.start("w"), x.end(2), x.groupdict(), x.expand("\\2\\g<w>"), x.lastgroup, x.regs)
for g in ("z", 3, -1, 1.5, None, "1"):
    show(x.group, g)
    show(x.start, g)
show(x.group, [])
print(copy.copy(p) is p, copy.deepcopy(x) is x, pickle.loads(pickle.dumps(p)) is p, hash(p) == hash(re.compile("(?P<w>\\w)(\\d)?")), p == re.compile("a"), p != 1)
show(pickle.dumps, x)
show(setattr, p, "flags", 1)
show(p.groupindex.__class__.__name__.upper)
try: p.groupindex["a"] = 1
except TypeError as e: print(e)
show(re.Pattern)
show(re.Match)
show(p.search, 5)
show(p.search, "a", "b")
show(re.compile, 5)
show(re.compile, p, re.I)
print(re.compile(p) is p, p.search(string="xa", pos=1, endpos=2), p.findall("a1b", 1), p.split("a1-b", 1), p.fullmatch("a1", 0, 1))
b = bytearray(b"abc")
i = re.finditer(b"\\w", b)
print(next(i).group(), re.match(b"a", b).group(), re.match(b"a", memoryview(b)).group())
show(b.extend, b"x")
del i
b.extend(b"x")
mm = re.search(b"bcx", b)
b[:] = b"ab"
print(mm.group(), mm.span())
re.compile("(a)|b+?[c-e]", re.DEBUG)


# A pattern that never matches, alone and inside others
for p in ["(?!)", "a|(?!)", "(?!)|b", "x(?!)", "(?!)*", "(?:(?!))?b", "((?!)|a)+", "(?!)+?", "(?<!)", "(?=)", "(?<=)a"]:
    try:
        r = re.compile(p)
        print(p, [(m.span(), m.groups()) for m in r.finditer("a ;b")], r.search(""), r.fullmatch("b"))
    except Exception as e: print(p, type(e).__name__, e)
