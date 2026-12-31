"""The compiled half of jiter (Copyright (c) Samuel Colvin and contributors, MIT license), made for Viper. The reader is in _jiter, which pydantic_core uses too."""
import dataclasses
import datetime
import operator
import re
from decimal import Decimal
from enum import Enum
from uuid import UUID

from _accel import json_quote as _quote
from _jiter import JsonError, Parser, partial_mode as _partial
from _orj import float_text as _float_text

__version__ = "0"
__all__ = ["from_json", "to_json", "cache_clear", "cache_usage", "__version__", "LosslessFloat", "loads", "dumps"]
_FLOAT_ERROR = "Invalid float mode, should be `'float'`, `'decimal'` or `'lossless-float'`"
_CACHE_ERROR = "Invalid string cache mode, should be `'all'`, '`keys`', `'none`' or a `bool`"
_MAX_DEPTH = 200


_KINDS = {34: "string", 91: "array", 123: "object", 110: "null", 116: "bool", 102: "bool"}


class LosslessFloat:
    """Represents a float from JSON, by holding the underlying bytes representing a float from JSON."""
    __module__ = "jiter"
    __slots__ = ("_raw",)

    def __new__(cls, raw, /):
        self = object.__new__(cls)
        if isinstance(raw, str):
            raise TypeError("Can't extract `str` to `Vec`")
        self._raw = bytes(raw)
        float(self)
        return self

    def __init_subclass__(cls, **kwargs):
        raise TypeError("type 'jiter.LosslessFloat' is not an acceptable base type")

    def as_decimal(self, /):
        return Decimal(self._raw.decode())

    def __float__(self):
        p = Parser(self._raw, True, 0, False)
        try:
            c = p.peek()
            kind = _KINDS.get(c)
            if kind is not None:
                raise JsonError(f"expected float but found {kind}", p.i)
            if c < 0:
                raise JsonError("EOF while parsing a value", p.i)
            v = p.value(c)
            if p.peek() >= 0:
                raise JsonError("trailing characters", p.i)
        except JsonError as e:
            raise ValueError(e.describe(self._raw)) from None
        return float(v)

    def __bytes__(self):
        return self._raw

    def __str__(self):
        return self._raw.decode()

    def __repr__(self):
        return f"LosslessFloat({self})"


class _Exact(Parser):
    """Numbers with a point or an exponent as `make` wants them; a key twice is an error."""
    __slots__ = ("make", "unique")

    def number(self):
        start = self.i
        v = Parser.number(self)
        return v if self.make is None or type(v) is int else self.make(self.b[start:self.i])

    def value(self, c):
        if self.make is not None and (c == 73 or c == 78):
            start = self.i
            Parser.value(self, c)
            return self.make(self.b[start:self.i])
        return Parser.value(self, c)

    def key(self, k, r):
        if self.unique and k in r:
            text = k.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r").replace("\0", "\\0")
            raise JsonError(f'Detected duplicate key "{text}"', self.i)


def _lossless(raw):
    f = object.__new__(LosslessFloat)
    f._raw = raw
    return f


def from_json(json_data, /, *, allow_inf_nan=True, cache_mode="all", partial_mode=False, catch_duplicate_keys=False, float_mode="float"):
    if not isinstance(json_data, bytes):
        raise TypeError(f"'{type(json_data).__name__}' object is not an instance of 'bytes'")
    if type(allow_inf_nan) is not bool or type(catch_duplicate_keys) is not bool:
        raise TypeError(f"'{type(catch_duplicate_keys if type(allow_inf_nan) is bool else allow_inf_nan).__name__}' object is not an instance of 'bool'")
    if cache_mode != "all" and type(cache_mode) is not bool and cache_mode not in ("keys", "none"):
        raise (ValueError if isinstance(cache_mode, str) else TypeError)(_CACHE_ERROR)
    partial = _partial(partial_mode) if partial_mode is not False else 0
    if partial_mode is None:
        raise TypeError("Invalid partial mode, should be `'off'`, `'on'`, `'trailing-strings'` or a `bool`")
    if float_mode == "float" and not catch_duplicate_keys:
        p = Parser(json_data, allow_inf_nan, partial, False)
    else:
        if float_mode not in ("float", "decimal", "lossless-float"):
            raise (ValueError if isinstance(float_mode, str) else TypeError)(_FLOAT_ERROR)
        p = _Exact(json_data, allow_inf_nan, partial, False)
        p.quick = False
        p.unique = catch_duplicate_keys
        p.make = None if float_mode == "float" else _lossless if float_mode == "lossless-float" else lambda raw: Decimal(raw.decode())
    p.commas = False
    try:
        return p.run()
    except JsonError as e:
        raise ValueError(e.describe(json_data)) from None


_is_number = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?").fullmatch


def _text(s):
    if not s.isascii():
        s.encode()                                 # half a surrogate pair: UnicodeEncodeError
    return _quote(s, False)


def _offset(tz, moment):
    if tz is datetime.timezone.utc:
        return "Z"
    d = tz.utcoffset(moment)
    if d is None:
        return ""
    s = d.days * 86400 + d.seconds
    s += d.microseconds >= (500001 if s < 0 else 500000)
    if s == 0:
        return "Z"
    s = max(-1 << 31, min(s, (1 << 31) - 1))
    m = abs(s) // 60
    return f"{'-' if s < 0 else '+'}{m // 60:02}:{m % 60:02}"


def _clock(v):
    t = f"{v.hour:02}:{v.minute:02}:{v.second:02}"
    return f"{t}.{v.microsecond:06}" if v.microsecond else t


def _plain(v):
    """The text of a date, a time or a UUID; None for anything else."""
    if isinstance(v, datetime.datetime):
        return f"{v.year:04}-{v.month:02}-{v.day:02}T{_clock(v)}" + ("" if v.tzinfo is None else _offset(v.tzinfo, v))
    if isinstance(v, datetime.date):
        return f"{v.year:04}-{v.month:02}-{v.day:02}"
    if isinstance(v, datetime.time):
        return _clock(v) + ("" if v.tzinfo is None else _offset(v.tzinfo, None))
    if isinstance(v, UUID):
        h = f"{v.int:032x}"
        return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"
    return None


def _enum_value(v):
    try:
        return v._value_
    except AttributeError:
        return v.value


class _Writer:
    def __init__(self, indent, allow_inf_nan, fallback):
        self.out = []
        self.indent = indent
        self.inf = allow_inf_nan
        self.fallback = fallback
        self.depth = 0                             # against circles
        self.level = 0                             # of the layout

    def enter(self):
        if self.depth == _MAX_DEPTH:
            raise RecursionError(f"containers nested more than {_MAX_DEPTH} deep, or a circular reference")
        self.depth += 1

    def inf_nan(self, v):
        if not self.inf:
            raise ValueError("Out of range float values are not JSON compliant: " + ("nan" if v != v else "inf" if v > 0 else "-inf"))
        return "NaN" if v != v else "Infinity" if v > 0 else "-Infinity"

    def float(self, v):
        return self.inf_nan(v) if v != v or v - v != 0 else _float_text(v)

    def number(self, s):
        if _is_number(s):
            return s.replace("E", "e")
        if s in ("NaN", "Infinity", "-Infinity"):
            return self.inf_nan(float(s))
        raise ValueError(f'"{s}" is not a JSON number')

    def line(self):
        self.out.append("\n" + " " * (self.indent * self.level))

    def seq(self, v):
        self.enter()
        out = self.out
        out.append("[")
        first = True
        self.level += 1
        for x in v:
            if not first:
                out.append(",")
            first = False
            if self.indent is not None:
                self.line()
            self.value(x)
        self.level -= 1
        if not first and self.indent is not None:
            self.line()
        out.append("]")
        self.depth -= 1

    def pairs(self, items):
        self.enter()
        out = self.out
        out.append("{")
        first = True
        self.level += 1
        for k, x in items:
            if not first:
                out.append(",")
            first = False
            if self.indent is not None:
                self.line()
            out.append(_text(k) if type(k) is str else self.key(k, 0))
            out.append(":" if self.indent is None else ": ")
            self.value(x)
        self.level -= 1
        if not first and self.indent is not None:
            self.line()
        out.append("}")
        self.depth -= 1

    def key(self, k, depth):
        if isinstance(k, str):
            return _text(str.__str__(k))
        if k is None:
            return '"null"'
        if isinstance(k, bool):
            return '"true"' if k else '"false"'
        if isinstance(k, int):
            return f'"{int.__repr__(k)}"'
        if isinstance(k, float):
            return f'"{self.float(float.__float__(k))}"'
        s = _plain(k)
        if s is not None:
            return f'"{s}"'
        if isinstance(k, Enum):
            k = _enum_value(k)
        elif self.fallback is not None:
            k = self.fallback(k)
        else:
            raise TypeError(f"keys must be str, int, float, bool, None, datetime, date, time, UUID or Enum, not {type(k).__name__}")
        if depth == _MAX_DEPTH:
            raise RecursionError(f"a dict key is more than {_MAX_DEPTH} enum members or `fallback` results deep")
        return self.key(k, depth + 1)

    def value(self, v):
        t = type(v)
        if t is str:
            self.out.append(_text(v))
        elif t is int:
            self.out.append(int.__repr__(v))
        elif t is float:
            self.out.append(self.float(v))
        elif t is bool:
            self.out.append("true" if v else "false")
        elif v is None:
            self.out.append("null")
        elif t is dict:
            self.pairs(v.items())
        elif t is list or t is tuple:
            self.seq(v)
        elif t is Decimal:
            self.out.append(self.number(str(v)))
        else:
            self.other(v)

    def other(self, v):
        t = type(v)
        s = _plain(v) if t in (datetime.datetime, datetime.date, datetime.time, UUID) else None
        fields = None if s is not None else getattr(t, "__dataclass_fields__", None)
        if s is not None:
            self.out.append(f'"{s}"')
        elif fields is not None:
            self.pairs((n, getattr(v, n)) for n, f in fields.items() if f._field_type is dataclasses._FIELD)
        elif isinstance(v, Enum):
            self.instead(_enum_value(v))
        elif isinstance(v, str):
            self.out.append(_text(str.__str__(v)))
        elif isinstance(v, int):
            self.out.append(int.__repr__(v))
        elif isinstance(v, (list, tuple)):
            self.seq(list.__iter__(v) if isinstance(v, list) else tuple.__iter__(v))
        elif isinstance(v, dict):
            self.pairs(dict.items(v))
        elif isinstance(v, float):
            self.out.append(self.float(float.__float__(v)))
        elif isinstance(v, LosslessFloat):
            self.out.append(self.number(str(v).strip(" \t\n\r")))
        elif isinstance(v, Decimal):
            self.out.append(self.number(Decimal.__str__(v)))
        elif (s := _plain(v)) is not None:
            self.out.append(f'"{s}"')
        elif self.fallback is not None:
            self.instead(self.fallback(v))
        else:
            raise TypeError(f"Object of type {t.__name__} is not JSON serializable")

    def instead(self, v):
        self.enter()
        self.value(v)
        self.depth -= 1


def to_json(value, /, *, indent=None, allow_inf_nan=True, fallback=None):
    if indent is not None:
        indent = operator.index(indent)
        if indent < 0:
            raise OverflowError("can't convert negative int to unsigned")
        if indent > 1 << 40:
            raise MemoryError(f"cannot allocate an indent of {indent} spaces")
    w = _Writer(indent, allow_inf_nan, fallback)
    w.value(value)
    return "".join(w.out).encode()


loads = from_json
dumps = to_json


def cache_clear():
    """There is no cache of strings in Viper."""


def cache_usage():
    return 0
