import _string
import string
from string import Formatter, Template

t = Template("$who owes ${amt}$$ to $who")
print(t.substitute(who="a", amt=3), t.safe_substitute(who="b"), t.is_valid(), t.get_identifiers())
for bad in (lambda: t.substitute(who=1), lambda: Template("a\n $").substitute(), lambda: Template("$1").substitute()):
    try:
        bad()
    except (KeyError, ValueError) as e:
        print(type(e).__name__, e)
print(Template("$").is_valid(), Template("${ $a").safe_substitute(a=1))


class Pct(Template):
    delimiter = "%"
    idpattern = r"[a-z]+\.[a-z]+"


print(Pct("%a.b %% %{c.d}").substitute({"a.b": 1, "c.d": 2}))


class F(Formatter):
    def get_value(self, key, args, kwargs):
        return kwargs.get(key, f"<{key}>") if isinstance(key, str) else args[key]

    def convert_field(self, value, conversion):
        return str(value).upper() if conversion == "u" else super().convert_field(value, conversion)

    def format_field(self, value, spec):
        return super().format_field(value, spec) + "."


print(F().format("{0} {x!u} {y:>5} {} {{z}}" .replace("{} ", ""), 1, x="abc", y=7), F().vformat("{missing}", (), {}))
print(Formatter().format("{0[1]} {a.real:{w}} {b!r:>6}", [1, 2], a=5, w=4, b="q"), Formatter().format("{} {}", 1, 2))
print(list(Formatter().parse("a{b!r:>{w}}c{{d}}{}{0.x[1]:}")), list(Formatter().parse("")))
for s in ("{", "}", "{a", "{a!", "{a!r", "{a!rx}", "{a{b}}", "a{0:{1}", "{a[}"):
    try:
        print(list(Formatter().parse(s)))
    except ValueError as e:
        print(repr(s), e)
for s in ("0", "a.b[1][x].c", "1[2]", "a..b", "a[", "a[]", "a[1]b"):
    try:
        first, rest = _string.formatter_field_name_split(s)
        print(repr(first), list(rest))
    except ValueError as e:
        print(repr(s), e)
try:
    Formatter().format("{} {0}", 1)
except ValueError as e:
    print(e)
print(string.capwords("hello  big world"), string.capwords("a-b", "-"), len(string.printable))
