"""Serialization by the type of the value, without a schema."""
import re
from collections import Counter, OrderedDict, deque
from dataclasses import _FIELD
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network
from pathlib import Path
from types import GeneratorType
from uuid import UUID

from ._build import RECURSION_LIMIT
from ._errors import PydanticSerializationError, not_a, safe_repr
from ._ser_state import (ALL, EVERYTHING, FAILED, SerErr, bytes_json, bytes_out, complex_text, date_out, datetime_out, digits, json_float, key_text, lossy,
                         put_value, time_out, timedelta_out, too_deep, uuid_text, wrapped)
from ._url import MultiHostUrl, Url

NoneType = type(None)

EXACT = {
    NoneType: "none", int: "int", bool: "bool", float: "float", str: "str", list: "list", dict: "dict", OrderedDict: "ordered_dict", Counter: "counter",
    Decimal: "decimal", Fraction: "fraction", bytes: "bytes", tuple: "tuple", set: "set", frozenset: "frozenset", deque: "deque", datetime: "datetime",
    date: "date", time: "time", timedelta: "timedelta", bytearray: "bytearray", Url: "text", MultiHostUrl: "text", complex: "complex", UUID: "uuid",
}
BASES = {**EXACT, int: "int_subclass", float: "float_subclass", str: "str_subclass", GeneratorType: "generator", Path: "text", re.Pattern: "pattern",
         IPv4Address: "text", IPv6Address: "text"}
INSTANCES = (
    (int, "int_subclass"), (str, "str_subclass"), (bytes, "bytes"), (list, "list"), (tuple, "tuple"), (OrderedDict, "ordered_dict"), (Counter, "counter"),
    (dict, "dict"), (float, "float_subclass"), (bytearray, "bytearray"), (set, "set"), (frozenset, "frozenset"), (deque, "deque"), (datetime, "datetime"),
    (date, "date"), (time, "time"), (timedelta, "timedelta"), (Url, "text"), (MultiHostUrl, "text"), (Decimal, "decimal"), (Fraction, "fraction"),
    (UUID, "uuid"), (Enum, "enum"), (GeneratorType, "generator"), (Path, "text"), (re.Pattern, "pattern"), (complex, "complex"), (IPv4Address, "text"),
    (IPv6Address, "text"), (IPv4Network, "text"), (IPv6Network, "text"),
)
LEAVES = ("none", "bool", "int", "str")
EnumMeta = type(Enum)


def _has(v, name):
    try:
        getattr(v, name)
        return True
    except Exception:
        return False


def is_iterator(v):
    return hasattr(type(v), "__next__")


def kind_of(v):
    t = type(v)
    k = EXACT.get(t)
    if k is not None:
        return k
    if not isinstance(v, type):
        if _has(v, "__pydantic_serializer__"):
            return "serializable"
        if _has(v, "__dataclass_fields__"):
            return "dataclass"
    if type(t) is EnumMeta:
        return "enum"
    if is_iterator(v):
        return "generator"
    while t is not None:
        k = BASES.get(t)
        if k is not None:
            return k
        t = t.__base__
    for c, k in INSTANCES:
        if isinstance(v, c):
            return k
    return "unknown"


def raw_items(d):
    return d.items() if type(d) is dict else dict.items(d)


def raw(cls, v):
    """An iterable of the items of a list, tuple, set..., whatever a subclass makes of __iter__."""
    return v if type(v) is cls else cls.__iter__(v)


def unknown_type(v):
    return f"Unable to serialize unknown type: {safe_repr(type(v))}"


def unknown_text(v):
    try:
        return lossy(str(v))
    except Exception:
        return f"<Unserializable {type(v).__qualname__} object>"


def dataclass_pairs(v):
    fields = v.__dataclass_fields__
    if not isinstance(fields, dict):
        raise not_a(fields, "dict")
    for name, f in raw_items(fields):
        if f._field_type is _FIELD:
            yield name, getattr(v, name)


# --- to Python ---

def infer_python(v, st):
    k = kind_of(v)
    if k in LEAVES:
        if st.json and len(st.guard) >= RECURSION_LIMIT:
            raise too_deep()
        return v
    return python_known(k, v, st)


def python_known(k, v, st):
    if k in LEAVES:
        return infer_python(v, st)
    try:
        key = st.enter(v, 0)
    except ValueError:
        if st.json:
            raise
        return v
    f = (JSONABLE if st.json else PYTHON).get(k)
    r = v if f is None else f(v, st)
    del st.guard[key]
    return r


def _all(seq, st):
    """The items of a set: nothing can be said to leave some of them out."""
    include, exclude = st.include, st.exclude
    st.include = st.exclude = None
    r = [infer_python(x, st) for x in seq]
    st.include, st.exclude = include, exclude
    return r


def _some(seq, st, n):
    return [infer_python(x, st) for x in EVERYTHING.items(seq, st, n)]


def _list(v, st):
    return _some(raw(list, v), st, len(v))


def _tuple(v, st):
    return _some(raw(tuple, v), st, len(v))


def _set(v, st):
    return _all(raw(set, v), st)


def _frozenset(v, st):
    return _all(raw(frozenset, v), st)


def _deque(v, st):
    return _some(iter(v), st, len(v))


def _pairs(pairs, st):
    r = {}
    json = st.json
    include, exclude = st.include, st.exclude
    for k, x in pairs:
        if include is not None or exclude is not None:
            inside = EVERYTHING.next(k, include, exclude)
            if inside is None:
                continue
            st.include, st.exclude = inside
        k = infer_key(k, st) if json else infer_python(k, st)
        r[k] = infer_python(x, st)
    st.include, st.exclude = include, exclude
    return r


def _dict(v, st):
    return _pairs(raw_items(v), st)


def _ordered(v, st):
    return _pairs(v.items(), st)


def _dataclass(v, st):
    return _pairs(dataclass_pairs(v), st)


def _serializable(v, st):
    s = pydantic_serializer(v)
    if s is None:
        raise PydanticSerializationError(unknown_type(v))
    return call_serializer(s, v, st, None)


def _float(v, st):
    if st.config.inf_nan == "null" and (v != v or v in (_INF, -_INF)):
        return None
    return v if type(v) is float else float.__float__(v)


_INF = float("inf")


def _enum(v, st):
    return infer_python(v.value, st)


def _generated(v, st):
    return _some(v, st, None)


def _unknown_json(v, st):
    if st.fallback is not None:
        return infer_python(st.fallback(v), st)
    if st.unknown:
        return unknown_text(v)
    raise PydanticSerializationError(unknown_type(v))


def _unknown(v, st):
    return v if st.fallback is None else infer_python(st.fallback(v), st)


JSONABLE = {
    "int_subclass": lambda v, st: int.__index__(v), "float": _float, "float_subclass": _float, "decimal": lambda v, st: str(v),
    "fraction": lambda v, st: str(v), "str_subclass": lambda v, st: str.__str__(v), "bytes": lambda v, st: bytes_out(v, st.config.bytes),
    "bytearray": lambda v, st: bytes_out(v, st.config.bytes), "tuple": _tuple, "list": _list, "set": _set, "frozenset": _frozenset, "deque": _deque,
    "dict": _dict, "counter": _dict, "ordered_dict": _ordered, "datetime": lambda v, st: datetime_out(v, st.config.temporal),
    "date": lambda v, st: date_out(v, st.config.temporal), "time": lambda v, st: time_out(v, st.config.temporal),
    "timedelta": lambda v, st: timedelta_out(v, st.config.timedelta), "text": lambda v, st: str(v), "uuid": lambda v, st: uuid_text(v),
    "serializable": _serializable, "dataclass": _dataclass, "enum": _enum, "generator": _generated, "complex": lambda v, st: complex_text(v),
    "pattern": lambda v, st: str(v.pattern), "unknown": _unknown_json,
}
PYTHON = {                                  # the others are left as they are
    "tuple": lambda v, st: tuple(_tuple(v, st)), "list": _list, "set": lambda v, st: set(_set(v, st)), "frozenset": lambda v, st: frozenset(_frozenset(v, st)),
    "deque": lambda v, st: deque(_deque(v, st), v.maxlen), "dict": _dict, "ordered_dict": lambda v, st: OrderedDict(_ordered(v, st)),
    "counter": lambda v, st: Counter(_dict(v, st)), "serializable": _serializable, "dataclass": _dataclass,
    "generator": lambda v, st: SerializationIterator(v, infer_python, EVERYTHING, st), "fraction": lambda v, st: str(v), "unknown": _unknown,
}


# --- to JSON ---

def infer_json(v, w, st):
    json_known(kind_of(v), v, w, st)


def json_known(k, v, w, st):
    if k in LEAVES:
        if len(st.guard) >= RECURSION_LIMIT:
            if not st.unknown:
                raise too_deep()
            w.put('"..."')
        elif k == "str":
            w.string(v)
        elif k == "int":
            w.put(digits(v))
        else:
            w.put("null" if v is None else "true" if v else "false")
        return
    try:
        key = st.enter(v, 0)
    except ValueError:
        if not st.unknown:
            raise
        w.put('"..."')
        return
    WRITE[k](v, w, st)
    del st.guard[key]


def put_seq(write, seq, w, st):
    """A list, each item written by write."""
    w.open("[")
    first = True
    for x in seq:
        w.put(w.nl if first else "," + w.nl)
        first = False
        write(x, w, st)
    w.close("]", not first)


def _put_some(cls):
    return lambda v, w, st: put_seq(infer_json, EVERYTHING.items(raw(cls, v), st, len(v)), w, st)


def _put_all(cls):
    def write(v, w, st):
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        put_seq(infer_json, raw(cls, v), w, st)
        st.include, st.exclude = include, exclude
    return write


def _put_pairs(pairs, w, st):
    w.open("{")
    first = True
    include, exclude = st.include, st.exclude
    for k, x in pairs:
        if include is not None or exclude is not None:
            inside = EVERYTHING.next(k, include, exclude)
            if inside is None:
                continue
            st.include, st.exclude = inside
        k = infer_key(k, st)
        w.put(w.nl if first else "," + w.nl)
        first = False
        w.string(k)
        w.put(w.colon)
        infer_json(x, w, st)
    st.include, st.exclude = include, exclude
    w.close("}", not first)


def put_float(x, w, inf_nan):
    if x != x or x in (_INF, -_INF):
        if inf_nan == "null":
            w.put("null")
            return
        if inf_nan == "strings":
            w.put(f'"{json_float(x)}"')
            return
    w.put(json_float(x))


def _put_serializable(v, w, st):
    s = pydantic_serializer(v)
    if s is None:
        raise PydanticSerializationError(unknown_type(v))
    call_serializer(s, v, st, w)


def _put_unknown(v, w, st):
    if st.fallback is not None:
        infer_json(st.fallback(v), w, st)
    elif st.unknown:
        w.string(unknown_text(v))
    else:
        raise SerErr(FAILED, unknown_type(v))


WRITE = {
    "int_subclass": lambda v, w, st: w.put(digits(int.__index__(v))), "float": lambda v, w, st: put_float(v, w, st.config.inf_nan),
    "float_subclass": lambda v, w, st: put_float(float.__float__(v), w, st.config.inf_nan), "decimal": lambda v, w, st: w.string(str(v)),
    "fraction": lambda v, w, st: w.string(str(v)), "str_subclass": lambda v, w, st: w.string(str.__str__(v)),
    "bytes": lambda v, w, st: w.string(bytes_json(v, st.config.bytes)), "bytearray": lambda v, w, st: w.string(bytes_json(v, st.config.bytes)),
    "tuple": _put_some(tuple), "list": _put_some(list), "set": _put_all(set), "frozenset": _put_all(frozenset),
    "deque": lambda v, w, st: put_seq(infer_json, EVERYTHING.items(iter(v), st, len(v)), w, st), "dict": lambda v, w, st: _put_pairs(raw_items(v), w, st),
    "counter": lambda v, w, st: _put_pairs(raw_items(v), w, st), "ordered_dict": lambda v, w, st: _put_pairs(v.items(), w, st),
    "datetime": lambda v, w, st: put_value(w, datetime_out(v, st.config.temporal)), "date": lambda v, w, st: put_value(w, date_out(v, st.config.temporal)),
    "time": lambda v, w, st: put_value(w, time_out(v, st.config.temporal)), "timedelta": lambda v, w, st: put_value(w, timedelta_out(v, st.config.timedelta)),
    "text": lambda v, w, st: w.string(str(v)), "uuid": lambda v, w, st: w.string(uuid_text(v)), "serializable": _put_serializable,
    "dataclass": lambda v, w, st: _put_pairs(dataclass_pairs(v), w, st), "enum": lambda v, w, st: infer_json(v.value, w, st),
    "generator": lambda v, w, st: put_seq(infer_json, EVERYTHING.items(v, st, None), w, st), "complex": lambda v, w, st: w.string(complex_text(v)),
    "pattern": lambda v, w, st: w.string(str(v.pattern)), "unknown": _put_unknown,
}


# --- keys of JSON objects ---

def infer_key(v, st):
    return key_known(kind_of(v), v, st)


def key_known(k, v, st):
    if k == "str" or k == "str_subclass":
        s = str.__str__(v)
        if not s.isascii():
            s.encode()
        return s
    f = KEYS.get(k)
    if f is None:
        raise TypeError(f"`{k}` not valid as object key")
    return f(v, st)


def number_key(v, st=None):
    return lossy(str(v))


def bool_key(v, st=None):
    return "true" if v else "false"


def _float_key(v, st):
    return "None" if st.config.inf_nan == "null" and _float(v, st) is None else lossy(str(v))


def _tuple_key(v, st):
    return ",".join([infer_key(x, st) for x in raw(tuple, v)])


def _hashed_key(v, st):
    hash(v)
    return str(v)


def _unknown_key(v, st):
    if st.fallback is not None:
        return infer_key(st.fallback(v), st)
    if st.unknown:
        return unknown_text(v)
    raise PydanticSerializationError(unknown_type(v))


KEYS = {
    "none": lambda v, st: "None", "int": number_key, "int_subclass": number_key, "float": _float_key, "float_subclass": _float_key, "decimal": number_key,
    "fraction": number_key, "bool": bool_key, "bytes": lambda v, st: bytes_out(v, st.config.bytes), "bytearray": lambda v, st: bytes_out(v, st.config.bytes),
    "datetime": lambda v, st: key_text(datetime_out(v, st.config.temporal)), "date": lambda v, st: key_text(date_out(v, st.config.temporal)),
    "time": lambda v, st: key_text(time_out(v, st.config.temporal)), "timedelta": lambda v, st: key_text(timedelta_out(v, st.config.timedelta)),
    "uuid": lambda v, st: uuid_text(v), "text": number_key, "tuple": _tuple_key, "dataclass": _hashed_key, "serializable": _hashed_key,
    "enum": lambda v, st: infer_key(v.value, st), "complex": lambda v, st: complex_text(v), "pattern": lambda v, st: lossy(str(v.pattern)),
    "unknown": _unknown_key,
}


# --- values that bring their serializer ---

SERIALIZER = []                             # the class SchemaSerializer, put here by its module


def pydantic_serializer(v):
    s = getattr(v, "__pydantic_serializer__", None)
    cls = SERIALIZER[0]
    if type(s) is cls:
        return s
    if s is None and not hasattr(v, "__pydantic_serializer__"):
        return None
    if hasattr(s, "rebuild"):               # a stand-in of pydantic: the class was not complete
        r = s.rebuild(parent_namespace_depth=0)
        if r is not None:
            s = r
    if type(s) is not cls:
        raise not_a(s, "SchemaSerializer")
    return s


def call_serializer(s, v, st, w):
    old = st.config
    st.config = s._modes
    r = s._serializer.to_python(v, st) if w is None else s._serializer.json(v, w, st)
    st.config = old
    return r


class SerializationIterator:
    """A generator whose items are serialized when they are asked for."""
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_iterator", "index", "_item", "_state", "_filter", "_resolved")

    def __init__(self, iterator, item, filter, st):
        self._iterator = iterator
        self.index = 0
        self._item = item
        self._state = st.copy()
        self._filter = filter
        self._resolved = False

    def __iter__(self):
        return self

    def __next__(self):
        st = self._state.copy()
        f = self._filter
        free = f.plain and st.include is None and st.exclude is None
        for x in self._iterator:
            if free:
                inside = ALL
            else:
                if not self._resolved:
                    wrapped(st.include, None)
                    wrapped(st.exclude, None)
                    self._resolved = True
                inside = f.next(self.index, st.include, st.exclude)
            self.index += 1
            if inside is not None:
                st.include, st.exclude = inside
                r = self._item(x, st)
                st.finish()
                return r
        raise StopIteration

    def __repr__(self):
        return f"SerializationIterator(index={self.index}, iterator={self._iterator!r})"

    __str__ = __repr__
