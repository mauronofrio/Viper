"""orjson: numbers, texts, dates, options, errors and the reader, with the same output as in CPython."""
import collections
import dataclasses
import datetime
import enum
import json
import random
import struct
import uuid
import zoneinfo

import orjson


def show(what, *args, **kwargs):
    try:
        print(what(*args, **kwargs))
    except Exception as e:
        print(type(e).__module__, type(e).__name__, e, repr(e.__cause__), getattr(e, "pos", None), getattr(e, "lineno", None), getattr(e, "colno", None))


O = [n for n in dir(orjson) if n.startswith("OPT_")]
print([(n, getattr(orjson, n)) for n in O], orjson.dumps, orjson.loads, orjson.dumps.__module__, orjson.Fragment)
print(orjson.JSONEncodeError, orjson.JSONDecodeError.__mro__)

# Numbers
for x in (1.0, 0.0, -0.0, 1e15, 1e16, 1.5e16, 123456789012345680.0, 1e22, 1.5e300, 1e-4, 1e-5, 1.5e-5, 1e-6, 1e-7, 5e-324, 1.7976931348623157e308, 123456.789, 0.1, 1e100, -2.5, 100.0, 9007199254740993.0, float("nan"), float("inf"), -float("inf")):
    print(orjson.dumps(x), end=" ")
print()
rnd = random.Random(5)
floats = [struct.unpack("<d", rnd.randbytes(8))[0] for _ in range(3000)] + [rnd.random() * 10 ** rnd.randint(-8, 18) for _ in range(3000)] + [round(rnd.random() * 1000, rnd.randint(0, 6)) for _ in range(3000)]
text = orjson.dumps(floats)
total = 0
for part in text[1:-1].split(b","):
    total = (total * 31 + hash(float(part) if part != b"null" else 0.5) + len(part)) % 1000000007
print(len(text), total, [x for x, y in zip(floats, orjson.loads(text)) if x != y and x == x and y is not None], text[:300], text[-300:])
for n in (0, -1, 2**31, 2**53 - 1, 2**53, -2**53, 2**63 - 1, 2**63, 2**64 - 1, 2**64, -2**63, -2**63 - 1, True):
    show(orjson.dumps, n)
    show(orjson.dumps, n, option=orjson.OPT_STRICT_INTEGER)
    show(orjson.dumps, {n: 1}, option=orjson.OPT_NON_STR_KEYS)

# Texts
print(orjson.dumps("".join(map(chr, range(200))) + "\u2028é😀"))
for i in range(20):
    print(orjson.dumps("a" * i + '"' + "é" * (i % 3) + "\\" + "b" * i + "\n\x1f"), end=" ")
print()
for bad in ("\ud800", ["a\udfff"], {"\ud800": 1}, {"a": "x\udc00"}):
    show(orjson.dumps, bad)
    show(orjson.dumps, bad, option=orjson.OPT_SORT_KEYS)

# Containers and layout
tree = {"b": [1, [], {}, (), (2, 3)], "a": {"z": None, "é": True, "A": [[[]]]}, "": [{"x": 1.5}]}
for option in (0, orjson.OPT_INDENT_2, orjson.OPT_SORT_KEYS, orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS | orjson.OPT_APPEND_NEWLINE):
    print(orjson.dumps(tree, option=option).decode())


class S(str): pass
class I(int): pass
class L(list): pass
class D(dict): pass
class T(tuple): pass
class F(float): pass
NT = collections.namedtuple("NT", "x y")
class Color(enum.Enum):
    RED = "r"
    TWO = 2
    LIST = (1, 2)
class IE(enum.IntEnum):
    A = 7
class SE(enum.StrEnum):
    A = "seven"


for v in (S("s"), I(5), L([1]), D(a=1), T((1,)), F(1.5), NT(1, 2), Color.RED, Color.LIST, IE.A, SE.A, collections.OrderedDict(b=1, a=2), collections.defaultdict(int, x=1), collections.Counter("aab"), object(), {1}, b"x", 1j, range(3), collections.deque(), print, int, len, S, iter([])):
    show(orjson.dumps, v)
    show(orjson.dumps, v, option=orjson.OPT_PASSTHROUGH_SUBCLASS)
    show(orjson.dumps, [v], lambda x: "default")

# Dates
Z = zoneinfo.ZoneInfo("UTC")
tz = datetime.timezone
dates = [datetime.datetime(2024, 2, 29, 1, 2, 3), datetime.datetime(1, 1, 1, 0, 0, 0, 5), datetime.datetime(999, 12, 31, 23, 59, 59, 999999), datetime.datetime(2020, 1, 1, tzinfo=tz.utc),
         datetime.datetime(2020, 1, 1, 0, 0, 0, 120000, tzinfo=tz(datetime.timedelta(hours=5, minutes=30))), datetime.datetime(2020, 1, 1, tzinfo=tz(-datetime.timedelta(hours=3, minutes=30, seconds=31))),
         datetime.datetime(2020, 1, 1, tzinfo=tz(datetime.timedelta(seconds=29))), datetime.datetime(2020, 1, 1, tzinfo=Z), datetime.date(12, 3, 4), datetime.time(1, 2, 3), datetime.time(1, 2, 3, 40), datetime.time(1, tzinfo=tz.utc)]
for d in dates:
    for option in (0, orjson.OPT_NAIVE_UTC, orjson.OPT_UTC_Z, orjson.OPT_NAIVE_UTC | orjson.OPT_UTC_Z, orjson.OPT_OMIT_MICROSECONDS, orjson.OPT_PASSTHROUGH_DATETIME):
        show(orjson.dumps, d, option=option)
    show(orjson.dumps, {d: 1}, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_UTC_Z)


class Odd(datetime.tzinfo):
    def utcoffset(self, dt):
        return None


show(orjson.dumps, datetime.datetime(2020, 1, 1, tzinfo=tz.utc).astimezone(tz(datetime.timedelta(hours=-11))))
show(orjson.dumps, datetime.timedelta(1))
for u in (uuid.UUID(int=0), uuid.UUID(int=5), uuid.UUID("12345678-9abc-def0-8234-56789abcdef0"), uuid.UUID(int=2**128 - 1)):
    print(orjson.dumps([u]), orjson.dumps({u: u}, option=orjson.OPT_NON_STR_KEYS))

# Keys that are not texts
keys = {1: 1, "b": 2, None: 3, 1.5: 4, float("nan"): 5, Color.RED: 6, IE.A: 7, S("z"): 8, datetime.date(2020, 1, 1): 9, False: 10}
show(orjson.dumps, keys)
print(orjson.dumps(keys, option=orjson.OPT_NON_STR_KEYS), orjson.dumps(keys, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_SORT_KEYS))
for k in ((1,), frozenset(), b"x", Color.LIST):
    show(orjson.dumps, {k: 1}, option=orjson.OPT_NON_STR_KEYS)
show(orjson.dumps, {S("x"): 1})


# Dataclasses
@dataclasses.dataclass
class P:
    x: int
    _hidden: int = 1
    y: "P | None" = None
    c: dataclasses.InitVar[int] = 3

    def __post_init__(self, c):
        self.extra = c


@dataclasses.dataclass(slots=True)
class Q:
    x: int
    _hidden: int = 1
    y: object = None


@dataclasses.dataclass
class Only:
    _a: int = 1


@dataclasses.dataclass
class Empty:
    pass


class Sub(P): pass


for v in (P(1), P(1, y=P(2)), Q(1, y=Q(3)), Only(), Empty(), Sub(1), P):
    show(orjson.dumps, v)
    show(orjson.dumps, v, option=orjson.OPT_PASSTHROUGH_DATACLASS)
    show(lambda: orjson.dumps(v, option=orjson.OPT_INDENT_2).decode())


# default
class C:
    def __init__(self, n):
        self.n = n


def down(x):
    if x.n == 0:
        return "end"
    return C(x.n - 1)


def fails(x):
    raise KeyError("no")


show(orjson.dumps, [C(3), {"k": C(1)}], down)
show(orjson.dumps, C(300), default=down)
show(orjson.dumps, C(254), default=down)
show(orjson.dumps, C(255), default=down)
show(orjson.dumps, C(1), default=fails)
show(orjson.dumps, C(1), 5)
nested = []
for i in range(300):
    nested = [nested]
    if i in (252, 253, 254, 255):
        show(orjson.dumps, nested)
loop = {}
loop["x"] = loop
show(orjson.dumps, loop)

# Fragments and arguments
for f in (b"{}", "[1]", "", b"no json", 1, None, bytearray(b"1"), "\ud800"):
    show(orjson.dumps, [orjson.Fragment(f)])
for a, k in (((), {}), ((1, 2), {}), ((), {"contents": 1})):
    show(orjson.Fragment, *a, **k)
show(getattr, orjson.Fragment(b""), "contents")
show(setattr, orjson.Fragment(b""), "contents", 1)
for a, k in (((), {}), ((1, 2), {}), ((1, 2, 3), {}), ((1, 2, 3, 4), {}), ((1, None, 1 << 12), {}), ((1, None, -1), {}), ((1, None, True), {}), ((1, None, 1.0), {}), ((1, None, None), {}), ((1,), {"x": 1}), ((1, None), {"default": None}), ((1, None, None), {"option": 1}), ((1,), {"option": None, "default": None})):
    show(orjson.dumps, *a, **k)

# Reading
for a in ((), (1,), (None,), (1, 2), ("",), (b"",), (" ",), ("\ud800",), (b"\xff",), (b"\xef\xbb\xbf1",), (S("1"),), (bytearray(b"[1]"),), (memoryview(b"[1]x")[:3],)):
    show(orjson.loads, *a)
for t in ("null", " true ", "false", "0", "-0", "-0.0", "0e5", "1E+2", "18446744073709551615", "18446744073709551616", "-9223372036854775808", "-9223372036854775809", "9223372036854775807", "9223372036854775808", "1e-400", "-1e-400", "0.1", "123456789012345678901234567890",
          "2.2250738585072011e-308", '"\\u00e9\\ud83d\\ude00\\n\\/\\"\\\\\\b\\f\\r\\t\\u0000"', '"é😀"', "[]", "{}", " [ 1 , 2 ] ", '{ "a" : 1 , "a" : 2 , "\\u0061" : 3 }', '[[[{"x":[]}]]]'):
    v = orjson.loads(t)
    print(repr(v), type(v).__name__, end=" ")
print()
good = '{"a":[1,-2.5e3,"x\\n\\ud83d\\ude00é",true,false,null],"key":{"k":"v"}}'
for i in range(len(good)):
    show(orjson.loads, good[:i])
for t in ("-", "-a", "01", "-01", "1.", "1.a", "1e", "1e+", "1ea", "1e999", "-1e999", ".5", "+1", "nan", "NaN", "Infinity", "tru", "trux", "fals", "falsy!", "nul", "nulx", "t", "[1,]", "[1 ,\n ]", '{"a":1,}', "[,", "[1 2]", '{"a" 1}', "{1:2}", '{"a":}', '{"a":1 "b"', "é]", '"é', '"\n"', '"\\x"', '"\\u12"', '"\\u12g4"', '"\\ud800"',
          '"\\ud800x"', '"\\ud800\\u12"', '"\\ud800\\u0041"', '"\\udc00"', '"\\ud800\\', '"\\ud83d\\ud', '"\\', '"\\u', '"é\x01"', "1 2", "[1]]", "{}{", "\x00", "1\x00", "[\n\n  1,\n  x\n]", "'a'", "/**/1", "]", "}", ":", '["a\\q"]', '{"é":1,\n"b":tru}'):
    show(orjson.loads, t)
for n in (1023, 1024, 1025):
    show(lambda: len(orjson.loads("[" * n + "]" * n)))
    show(lambda: len(orjson.loads('{"a":' * n + "1" + "}" * n)))

# There and back, against json
def make(depth):
    kind = rnd.randint(0, 9 if depth else 6)
    if kind < 2:
        return rnd.choice([None, True, False, rnd.randint(-10, 10), rnd.getrandbits(62), -rnd.getrandbits(40)])
    if kind < 3:
        return rnd.random() * 10 ** rnd.randint(-10, 20)
    if kind < 7:
        return "".join(rnd.choice('abcdefgh"\\\n\té€😀 \x00/') for _ in range(rnd.randint(0, 30)))
    if kind < 8:
        return [make(depth - 1) for _ in range(rnd.randint(0, 6))]
    return {str(make(0)): make(depth - 1) for _ in range(rnd.randint(0, 6))}


same = 0
for i in range(1500):
    v = make(5)
    a = orjson.dumps(v)
    p = orjson.dumps(v, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS)
    same += json.loads(a) == v and orjson.loads(a) == v and orjson.loads(p) == v and orjson.loads(json.dumps(v, indent=1)) == v and orjson.loads(json.dumps(v, ensure_ascii=False)) == v
    if i % 100 == 0:
        print(a[:200])
print(same)
