import re
import warnings

warnings.simplefilter("ignore")
import sre_constants
import sre_compile
import sre_parse
from re import _parser, _constants


def rules(p, flags=0):
    t = _parser.parse(p, flags)
    return list(t), t.getwidth(), t.state.groups, t.state.groupdict


for p in (r"a+b?", r"(?P<x>\d{2,3})|[a-z_]*?$", r"(?i:É)[^\W]", r"(?<=ab)c(?!d)", r"(a)(?(1)b|c)\1"):
    print(rules(p))
sre_parse.parse(r"x[ab]{2}(?:y|z)").dump()
for p in ("(", "a**", "[b-a]", r"\8", "(?P<1>a)"):
    try:
        sre_parse.parse(p)
    except re.error as e:
        print(type(e).__name__, e)
print(sre_compile.compile(r"(\w+)@", re.I).findall("a@ B@"), sre_constants.error is re.error, _constants.MAXREPEAT, sre_constants.MAGIC == _constants.MAGIC)
s = re.Scanner([(r"[a-z]\w*", lambda s, t: ("name", t, s.match.start())), (r"\d+", lambda s, t: int(t)), (r"\s+", None), (r"=", "eq")])
print(s.scan("ab = 12 c3 ? d"), s.scan(""))
