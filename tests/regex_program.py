"""What tests/test_packages.py runs with Python and with Viper."""
import copy
import pickle
import weakref

import regex


def show(f, *a, **k):
    try:
        print(f(*a, **k))
    except Exception as e:
        print(type(e).__name__, e)


print(regex.__version__, regex.findall(r"\p{Lu}\w+", "Ciao Mondo Étà ñandú"), regex.sub(r"(\w)(\w)", r"\2\1", "abcdef"))
m = regex.match(r"(?P<a>\d+)(?:-(?P<b>\w+))*", "12-ab-cd-ef")
print(m, m.captures("b"), m.spans("b"), m.groupdict(), m["a"], m[0], m.pos, m.endpos, m.partial, m.lastgroup, m.string, m.regs, m.capturesdict())
print(m.re is regex.compile(r"(?P<a>\d+)(?:-(?P<b>\w+))*"), m.expand(r"\1"), copy.copy(m) is not None)

print(regex.search(r"(?:colour){e<=2}", "my color is"), regex.search(r"(?b)(?:hello){e<=1}", "helo").fuzzy_counts)
print(regex.fullmatch(r"\((?:[^()]|(?R))*\)", "(a(b)c)"), regex.split(r"[,;]", "a,b;c"), regex.findall(r"\X", "e\u0301a😀"))
print([x.group() for x in regex.finditer(r"(?<=\b)\w+", "uno due tre")], regex.findall(r"\w\w", "abcd", overlapped=True))
print(regex.subn("a", lambda m: m[0].upper(), "banana", 2), regex.subf(r"(\w+) (\w+)", "{2} {1}", "hello world"))
print(list(regex.splititer(r"\s", "a b c")), regex.match("abc", "ab", partial=True), regex.search(r"(?r)\d", "1 2 3"))
print(regex.compile(r"\L<w>", w=["uno", "due"]).findall("uno due tre"), regex.findall(r"[[a-z]--[aeiou]]", "hello", flags=regex.V1), regex.search("(?i)STRASSE", "straße", regex.F))

p = regex.compile(rb"\d+", regex.I)
print(p, p.pattern, p.flags, p.groups, p.groupindex, p.findall(b"a1b22"), regex.escape("a.b c"), weakref.ref(p)() is p, regex.Pattern[str])
print(copy.deepcopy(p) is p, hash(p) == hash(p), p == regex.compile(rb"\d+", regex.I), pickle.loads(pickle.dumps(p)) == p, type(p))
print(regex.sub(b"y", bytearray(b"a"), bytearray(b"xyz")), regex.split(b":", memoryview(b"a:b")))

# arguments that are numbers and None, by position and by name
p = regex.compile("a")
print(p.match("a", timeout=2.5), p.match("ba", 1, None, None, True), p.match("a", concurrent=True), p.fullmatch("bab", 1, 2))


class Name(str):
    def __getitem__(self, i):
        return Name(super().__getitem__(i))


print([type(x).__name__ for x in [*regex.split(":", Name("a:b")), *regex.findall("[a-z]", Name("a:b")), regex.match("a", Name("a")).group()]])

# strings with one, two and four bytes for each character
t = "è" * 5000 + "x"
print(len(regex.findall("è", t)), regex.search("x", t).start(), regex.sub(r"[^\p{L}]", "", "a1è2漢3😀"), regex.search("漢", "a漢").span(), regex.search(r"\N{SNOWMAN}", "☃").span())

show(regex.compile, "(a")
show(regex.compile, "a{2,1}")
show(regex.compile, p, regex.I)
show(setattr, m, "pos", 3)
show(m.group, "zz")
show(regex.match, "a", 3)
show(regex.match, "a", b"a")
show(regex.match, p, "a", regex.I)
show(regex.search, "(?:(?:a?){30})a{30}b", "a" * 34, timeout=0.05)
m.detach_string()
print(m.string)
