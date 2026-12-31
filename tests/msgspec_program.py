"""msgspec: its compiled half is one of Viper's own; for test_packages.py."""
import dataclasses
import datetime
import decimal
import enum
import math
import uuid
from typing import Annotated, Any, Generic, Literal, NamedTuple, TypedDict, TypeVar
import msgspec
from msgspec import Meta, Struct, UNSET, UnsetType, field


def t(f, *a, **k):
    try:
        r = f(*a, **k)
    except Exception as e:
        r = type(e).__name__, str(e)
    print(ascii(show(r)))


def show(r):
    if type(r) is msgspec.Raw: return "Raw", bytes(r)
    if type(r) is M.Ext: return "Ext", r.code, r.data
    return {k: show(v) for k, v in r.items()} if type(r) is dict else r


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"


class Level(enum.IntEnum):
    LOW = 1
    HIGH = 1000


class Address(Struct, frozen=True, order=True):
    street: str
    number: Annotated[int, Meta(ge=1, le=999)] = 1


class User(Struct, rename="camel", omit_defaults=True, kw_only=True):
    first_name: str
    age: Annotated[int, Meta(gt=0)] = 1
    email: str | None = None
    groups: set[str] = field(default_factory=set)
    address: Address | None = None
    seen: datetime.datetime | UnsetType = UNSET
    colors: list[Color] = []


class Get(Struct, tag=True):
    key: str


class Put(Struct, tag="put", forbid_unknown_fields=True):
    key: str
    value: Any


class Row(Struct, array_like=True, tag=7):
    x: int
    y: float = 0.5


class Post(Struct):
    low: int
    high: int

    def __post_init__(self):
        if self.low > self.high:
            raise ValueError("`low` may not be greater than `high`")


@dataclasses.dataclass
class Data:
    a: int
    b: dict[int, tuple[int, str]] = dataclasses.field(default_factory=dict)


class Movie(TypedDict, total=False):
    name: str
    year: int


class Pair(NamedTuple):
    left: int
    right: str = "r"


T = TypeVar("T")


class Box(Struct, Generic[T]):
    item: T
    more: list[T] = []


J, M = msgspec.json, msgspec.msgpack
utc = datetime.timezone.utc
when = datetime.datetime(2026, 12, 31, 23, 59, 58, 120000, utc)
user = User(first_name="Zoë \"\\\n\x01", age=30, groups={"a"}, address=Address("Main", 5), seen=when, colors=[Color.RED])
print(user, Address("b") < Address("c"), hash(Address("x")) == hash(Address("x")), Address.__struct_fields__, User.__struct_encode_fields__)
for mod in (J, M):
    data = mod.encode(user)
    print(data, mod.decode(data, type=User) == user, mod.decode(data))
values = [0, -1, 23, 127, 128, -32, -33, 255, 256, -128, -129, 65535, 65536, -32768, -32769, 2**31, 2**32, -2**31 - 1, 2**63, 2**64 - 1, -2**63, 2**64, 1.0, -0.0, 0.1, 1e16, 1e15, 1.5e300, 1e-5, 1.25e-7, 123456789.125, math.inf, math.nan,
          "", "a" * 31, "a" * 32, "é" * 200, "\u2028\x7f", b"", b"abcd", bytearray(b"xy"), memoryview(b"xyz"), None, True, [1, [2]], (1, 2), {1: 2, 1.5: "x", "k": None}, frozenset({3}), Color.BLUE, Level.HIGH, uuid.UUID(int=5), decimal.Decimal("1.50"),
          datetime.date(1, 2, 3), datetime.time(1, 2, 3, 4), datetime.timedelta(-1, 5, 100), datetime.timedelta(3), datetime.timedelta(0), when, when.replace(tzinfo=None), when.astimezone(datetime.timezone(datetime.timedelta(hours=-3, minutes=-30))), datetime.datetime(1960, 1, 1, tzinfo=utc),
          Row(1), Get("k"), Put("k", [1]), Data(1, {2: (3, "x")}), Pair(1), Box(3), msgspec.Raw(b"[1]"), M.Ext(5, b"abc"), object, {(1, 2): 3}]
for v in values:
    t(J.encode, v)
    t(M.encode, v)
    t(msgspec.to_builtins, v)
for order in ("deterministic", "sorted", "bad"):
    t(J.encode, {"b": {3, 1}, "a": Put("k", {"z": 1, "é": 2})}, order=order)
t(J.Encoder(enc_hook=lambda x: str(x), decimal_format="number", uuid_format="hex").encode, [1j, decimal.Decimal("2.5"), uuid.UUID(int=1)])
t(J.Encoder().encode_lines, [1, {"a": 2}])
buf = bytearray(b"head"); J.Encoder().encode_into([1, 2], buf, -1); print(buf)

cases = [
    (User, '{"firstName": "x", "age": 0}'), (User, '{"age": 1}'), (User, '{"firstName": "x", "address": {"street": "s", "number": 1000}}'), (User, '{"firstName": "x", "colors": ["red", "green"]}'), (User, '{"firstName": "x", "seen": "2026-02-30T00:00:00Z"}'),
    (Get | Put, '{"key": "a", "type": "Get"}'), (Get | Put, '{"type": "put", "key": "a", "value": 1}'), (Get | Put, '{"type": "put", "key": "a", "value": 1, "z": 1}'), (Get | Put, '{"type": "x"}'), (Get | Put, '{"key": "a"}'), (Get | Put, '{"type": 5}'),
    (Row, "[7, 1]"), (Row, "[7, 1, 2, 3]"), (Row, "[8, 1]"), (Row, "[7]"), (Row, '["x"]'), (Row, "[]"), (Post, '{"low": 1, "high": 2}'), (list[Post], '[{"low": 1, "high": 2}, {"low": 3, "high": 2}]'),
    (Data, '{"a": 1, "b": {"2": [1, "x"]}}'), (Data, '{"a": 1, "b": {"2": [1, 5]}}'), (Data, '{"a": 1, "b": {"y": [1, "x"]}}'), (Data, '{"b": {}}'), (Movie, '{"name": "n", "other": [1, {"a": null}]}'), (Movie, '{"year": "x"}'), (Pair, "[1]"), (Pair, "[1, 2]"), (Pair, "[]"), (Pair, '[1, "a", 3]'),
    (Box[int], '{"item": 1, "more": [2]}'), (Box[int], '{"item": "x"}'), (Box[list[str]], '{"item": ["x"], "more": [[1]]}'),
    (int, "1"), (int, "1.0"), (int, "18446744073709551616"), (int, "-9223372036854775809"), (int, '"1"'), (float, "1"), (float, "1e400"), (float, "123456789012345678901234567890"), (bool, "true"), (bool, "1"), (None, "null"), (None, "1"), (str, "null"), (Any, "[1, 2.5, -0, 1e2, \"\\u00e9\\ud83d\\ude00\\n\", {}, {\"a\": []}]"),
    (Color, '"red"'), (Color, '"x"'), (Level, "1000"), (Level, "2"), (Literal["a", 1, None], '"a"'), (Literal["a", 1, None], "2"), (Literal[True, "x"], "false"), (int | str | None, "1.5"), (tuple[int, str], '[1, "a"]'), (tuple[int, str], "[1]"), (tuple[int, ...], "[1, 2]"), (set[int], "[1, 1]"), (frozenset[str], '["a", 2]'), (dict[str, int], '{"a": 1, "b": null}'), (dict[Color, int], '{"red": 1}'), (dict[int, int], '{"1": 1, "x": 2}'),
    (bytes, '"aGk="'), (bytes, '"aGk"'), (bytearray, '"aGk="'), (uuid.UUID, '"00000000-0000-0000-0000-00000000000f"'), (uuid.UUID, '"x"'), (decimal.Decimal, '"1.10"'), (decimal.Decimal, "1.10"), (decimal.Decimal, '"x"'),
    (datetime.datetime, '"2026-12-31T23:59:59.9999995Z"'), (datetime.datetime, '"2026-12-31 23:59:59+01:30"'), (datetime.datetime, '"2026-12-31"'), (Annotated[datetime.datetime, Meta(tz=True)], '"2026-12-31T00:00:00"'), (Annotated[datetime.datetime, Meta(tz=False)], '"2026-12-31T00:00:00Z"'), (datetime.date, '"2026-12-31"'), (datetime.date, '"2026-13-31"'), (datetime.time, '"01:02:03.5-0200"'), (datetime.timedelta, '"P1DT2H3M4.5S"'), (datetime.timedelta, '"-PT0.000001S"'), (datetime.timedelta, '"P1W"'), (datetime.timedelta, '"P1"'),
    (Annotated[str, Meta(pattern="^a+$", max_length=3)], '"aaaa"'), (Annotated[str, Meta(pattern="^a+$")], '"b"'), (Annotated[float, Meta(gt=0, multiple_of=0.5)], "0.7"), (Annotated[float, Meta(gt=0)], "0"), (Annotated[list[int], Meta(min_length=2)], "[1]"), (Annotated[dict, Meta(max_length=0)], '{"a": 1}'), (msgspec.Raw, ' [1, {"a": 2}] '), (dict[str, msgspec.Raw], '{"é": [1], "b": "x"}'),
    (list | tuple, "[]"), (int | Color | Level, "1"), (complex, "1"), (Annotated[int, Meta(pattern="x")], "1"),
]
for typ, text in cases:
    t(J.decode, text, type=typ)
    t(J.decode, text.encode(), type=typ, strict=False)
    try:
        value = J.decode(text)
    except msgspec.DecodeError as e:
        print(e)
        continue
    t(msgspec.convert, value, typ)
    t(M.decode, M.encode(value) if not isinstance(value, int) or value < 2**64 and value >= -2**63 else b"", type=typ)
for text in ("", " ", "[", "[1", "[1,", "[1,]", "[1 2]", "{", '{"a"', '{"a":', '{"a":1', '{"a":1,', '{"a":1,}', "{1:2}", '{"a" 1}', "nul", "nulk", "tru", "trux", "falsy", "01", "-", "-a", "1.", "1.a", "1e", "1e+", "+1", ".5", "NaN", '"', '"a', '"\\', '"\\x"', '"\\u12"', '"\\u12x4"', '"\\ud800"', '"\\ud800\\u0041"', '"\\udc00"', '"\n"', "1 2", "[] x", "é", '["é", x]', b'"\xff"', b'{"a": "\xff"}', b'\xff', "[1]\x00"):
    t(J.decode, text)
    t(J.decode, text, type=msgspec.Raw)
    t(J.format, text)
for data in (b"", b"\xc1", b"\x92\x01", b"\xa5abc", b"\x01\x02", b"\x81\x90\x01", b"\x81\x81\x01\x02\x01", b"\xd6\xff\x00\x00\x00\x01", b"\xc7\x03\x05abc", b"\xc7\x05\xffabcde", b"\xca\x3f\x80\x00\x00", b"\xa1\xff", b"\xd9\x02ab", b"\xc4\x02ab", b"\xdc\x00\x01\xc0", b"\xde\x00\x01\x01\x02", b"\xcf" + b"\xff" * 8, b"\xd3" + b"\xff" * 8):
    t(M.decode, data)
    t(M.decode, data, type=msgspec.Raw)
    t(M.decode, data, type=dict[int, int])
for indent in (-1, 0, 2):
    t(J.format, '{"a": [1, 2, {}], "b": {"c": "é"}, "d": []}', indent=indent)
t(J.Decoder(list[int]).decode_lines, "[1]\n[2, 3]\n\n[4]")
print(J.Decoder(list[int]), M.Decoder(User | None))
t(J.Decoder(float_hook=decimal.Decimal).decode, "[1.10, 2]")
t(J.Decoder(complex, dec_hook=lambda typ, x: typ(*x)).decode, "[1, 2]")
t(J.Decoder(complex, dec_hook=lambda typ, x: x).decode, "[1, 2]")


class Obj:
    def __init__(self, **k): self.__dict__.update(k)


t(msgspec.convert, Obj(firstName="x", age=3), User, from_attributes=True)
t(msgspec.convert, Obj(a=1), Data, from_attributes=True)
t(msgspec.convert, Obj(a=1), Data)
t(msgspec.convert, {"low": "1", "high": "2"}, Post, strict=False)
t(msgspec.convert, ["1", "true", "null", 1.0], tuple[int, bool, None, int], strict=False)
t(msgspec.structs.replace, Address("a", 2), number=3)
t(msgspec.structs.asdict, user.address)
t(msgspec.structs.astuple, user.address)
t(lambda: setattr(user.address, "street", 1))
t(User)
t(Address, "a", 1, 2)
t(Address, "a", street=1)
t(lambda: msgspec.structs.fields(Address))
t(lambda: msgspec.defstruct("P", [("x", int), ("y", int, 0)])(1))
t(lambda: type("Bad", (Struct,), {"__annotations__": {"a": int, "b": int}, "a": 1}))
match Address("m", 9):
    case Address(street, number):
        print(street, number)
t(J.schema, User)
t(J.schema, Get | Put)
t(lambda: msgspec.inspect.type_info(Data))
