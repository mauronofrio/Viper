"""The serializers of plain values and of containers."""
from collections import Counter, OrderedDict, deque
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from uuid import UUID

from ._base import PydanticUndefined
from ._build import need
from ._errors import SchemaError, PydanticSerializationError, not_a
from ._infer import (SerializationIterator, bool_key, infer_json, infer_key, infer_python, is_iterator, json_known, key_known, kind_of, number_key,
                     put_float, put_seq, python_known, raw, raw_items)
from ._input import err_text, is_i64
from ._models import a_class
from ._ser_state import (ALL, EVERYTHING, STRICT, TEXT, SerErr, bytes_json, bytes_of, bytes_out, complex_text, date_out, datetime_out, digits, filter_of, inf_nan_of,
                         key_text, lossy, put_value, temporal_of, time_out, timedelta_of, timedelta_out, unexpected, uuid_text, write_json)
from ._url import MultiHostUrl, Url


try:
    from _accel import all_plain, json_dict, json_list, json_models
except ImportError:                                # in CPython, for the tests
    all_plain = json_dict = json_list = None


class Ser:
    """to_python, json and key do what the schema says; the *_any ones obey serialize_as_any first."""
    __slots__ = ()
    name = ""
    plain = 0                           # the values that go out as they are, by their exact type: 1 None, 2 bool, 4 int, 8 float, 16 str

    def get_name(self):
        return self.name

    def retry(self):
        """If a union may try again accepting subclasses."""
        return False

    def default(self):
        """(value,) or None."""
        return None

    def model_table(self, st):
        """(class, table for json_model) if this is of a model with plain fields and nothing asks for more."""
        return None

    def key(self, v, st):
        return self.not_a_key(v, st, self.name)

    def not_a_key(self, v, st, name):
        if v is None:
            raise TypeError(f"`{name}` not valid as object key")
        return self.other_key(v, st)

    def other(self, v, st):
        st.mismatch(self.get_name(), v)
        return infer_python(v, st)

    def other_json(self, v, w, st):
        st.mismatch_json(self.get_name(), v)
        infer_json(v, w, st)

    def other_key(self, v, st):
        st.mismatch(self.get_name(), v)
        return infer_key(v, st)

    def __repr__(self):
        return f"{type(self).__name__}({self.get_name()})"


def python_of(s, st):
    return infer_python if st.as_any else s.to_python


def json_of(s, st):
    return infer_json if st.as_any else s.json


def key_of(s, st):
    return infer_key if st.as_any else s.key


class AnySerializer(Ser):
    __slots__ = ()
    name = "any"

    def to_python(self, v, st):
        return infer_python(v, st)

    def json(self, v, w, st):
        infer_json(v, w, st)

    def key(self, v, st):
        return infer_key(v, st)


ANY = AnySerializer()


class NoneSerializer(Ser):
    __slots__ = ()
    name = "none"
    plain = 1

    def to_python(self, v, st):
        return None if v is None else self.other(v, st)

    def json(self, v, w, st):
        if v is None:
            w.put("null")
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return "None" if v is None else self.other_key(v, st)


def _index(v):
    """An int from what counts as one in C, else None."""
    if type(v) is int:
        return v
    if isinstance(v, int):
        return int.__index__(v)
    if hasattr(type(v), "__index__"):
        try:
            return int.__index__(v.__index__())
        except Exception:
            return None


class IntSerializer(Ser):
    __slots__ = ()
    name = "int"
    plain = 4

    def retry(self):
        return True

    def to_python(self, v, st):
        if type(v) is int:
            return v
        if isinstance(v, int):
            if st.check == STRICT:
                raise unexpected(None)
            return int.__index__(v) if st.json else infer_python(v, st)
        return self.other(v, st)

    def json(self, v, w, st):
        i = _index(v)
        if i is None:
            self.other_json(v, w, st)
        else:
            w.put(digits(i))

    def key(self, v, st):
        return number_key(v) if isinstance(v, int) else self.other_key(v, st)


class BoolSerializer(Ser):
    __slots__ = ()
    name = "bool"
    plain = 2

    def to_python(self, v, st):
        return v if type(v) is bool else self.other(v, st)

    def json(self, v, w, st):
        if type(v) is bool or (type(v).__module__ == "numpy" and type(v).__name__ in ("bool", "bool_")):
            w.put("true" if v else "false")
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return bool_key(v) if type(v) is bool else self.other_key(v, st)


def _double(v):
    """A float from what counts as one in C, else None."""
    if type(v) is float:
        return v
    if isinstance(v, float):
        return float.__float__(v)
    t = type(v)
    if hasattr(t, "__float__") or hasattr(t, "__index__"):
        try:
            return float(v)
        except Exception:
            return None


class FloatSerializer(Ser):
    __slots__ = ("inf_nan",)
    name = "float"
    plain = 8

    def __init__(self, inf_nan):
        self.inf_nan = inf_nan

    def to_python(self, v, st):
        if type(v) is float:
            return v
        if isinstance(v, (float, int)):
            if st.check == STRICT:
                raise unexpected(None)
            return float(v) if st.json else infer_python(v, st)
        return self.other(v, st)

    def json(self, v, w, st):
        x = _double(v)
        if x is None:
            self.other_json(v, w, st)
        else:
            put_float(x, w, self.inf_nan)

    def key(self, v, st):
        return number_key(v) if isinstance(v, (float, int)) else self.other_key(v, st)


class NumberSerializer(Ser):
    """Decimal and Fraction."""
    __slots__ = ("name", "cls")

    def __init__(self, name, cls):
        self.name = name
        self.cls = cls

    def to_python(self, v, st):
        return python_known(self.name, v, st) if isinstance(v, self.cls) else self.other(v, st)

    def json(self, v, w, st):
        if isinstance(v, self.cls):
            json_known(self.name, v, w, st)
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return key_known(self.name, v, st) if isinstance(v, self.cls) else self.other_key(v, st)


class StrSerializer(Ser):
    __slots__ = ()
    name = "str"
    plain = 16

    def to_python(self, v, st):
        if type(v) is str:
            return v
        if isinstance(v, str):
            return str.__str__(v) if st.json else v
        return self.other(v, st)

    def json(self, v, w, st):
        if isinstance(v, str):
            w.string(v if type(v) is str else str.__str__(v))
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return lossy(str.__str__(v)) if isinstance(v, str) else self.other_key(v, st)


class BytesSerializer(Ser):
    __slots__ = ("mode",)
    name = "bytes"

    def __init__(self, mode):
        self.mode = mode

    def to_python(self, v, st):
        if isinstance(v, bytes):
            return bytes_out(v, self.mode) if st.json else v
        return self.other(v, st)

    def json(self, v, w, st):
        if isinstance(v, bytes):
            w.string(bytes_json(v, self.mode))
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return bytes_out(v, self.mode) if isinstance(v, bytes) else self.other_key(v, st)


class TimeSerializer(Ser):
    """datetime, time and timedelta."""
    __slots__ = ("name", "cls", "out", "mode")

    def __init__(self, name, cls, out, mode):
        self.name = name
        self.cls = cls
        self.out = out
        self.mode = mode

    def fits(self, v):
        return isinstance(v, self.cls)

    def to_python(self, v, st):
        if self.fits(v):
            return self.out(v, self.mode) if st.json else v
        return self.other(v, st)

    def json(self, v, w, st):
        if self.fits(v):
            put_value(w, self.out(v, self.mode))
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return key_text(self.out(v, self.mode)) if self.fits(v) else self.other_key(v, st)


class DateSerializer(TimeSerializer):
    __slots__ = ()

    def fits(self, v):
        return isinstance(v, date) and not isinstance(v, datetime)


class TextSerializer(Ser):
    """Values with one text: URLs, UUIDs."""
    __slots__ = ("name", "cls", "text")

    def __init__(self, name, cls, text):
        self.name = name
        self.cls = cls
        self.text = text

    def to_python(self, v, st):
        if isinstance(v, self.cls):
            return self.text(v) if st.json else v
        return self.other(v, st)

    def json(self, v, w, st):
        if isinstance(v, self.cls):
            w.string(self.text(v))
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return self.text(v) if isinstance(v, self.cls) else self.other_key(v, st)


class ComplexSerializer(TextSerializer):
    __slots__ = ()

    def key(self, v, st):
        return self.not_a_key(v, st, "complex")


class EllipsisSerializer(Ser):
    __slots__ = ()
    name = "ellipsis"

    def to_python(self, v, st):
        if v is ...:
            return v
        raise unexpected("Expected 'Ellipsis' object")

    def json(self, v, w, st):
        raise SerErr(TEXT, "'Ellipsis' can't be serialized to JSON")


def missing():
    from pydantic_core import MISSING
    return MISSING


class MissingSerializer(Ser):
    __slots__ = ("inner",)
    name = "missing-sentinel"

    def __init__(self, schema, config, defs, build):
        s = schema.get("schema")
        self.inner = None if s is None else build(s, config, defs)

    def retry(self):
        return self.inner is not None and self.inner.retry()

    def to_python(self, v, st):
        if v is missing():
            return v
        if self.inner is None:
            raise unexpected("Expected 'MISSING' sentinel")
        return python_of(self.inner, st)(v, st)

    def json(self, v, w, st):
        if self.inner is None or v is missing():
            raise SerErr(TEXT, "'MISSING' can't be serialized to JSON")
        json_of(self.inner, st)(v, w, st)

    def key(self, v, st):
        if self.inner is None or v is missing():
            return self.not_a_key(v, st, self.name)
        return key_of(self.inner, st)(v, st)


class NullableSerializer(Ser):
    __slots__ = ("inner", "plain")
    name = "nullable"

    def __init__(self, schema, config, defs, build):
        self.inner = build(need(schema, "schema"), config, defs)
        self.plain = self.inner.plain | 1

    def retry(self):
        return self.inner.retry()

    def to_python(self, v, st):
        if v is None:
            return None
        return infer_python(v, st) if st.as_any else self.inner.to_python(v, st)

    def json(self, v, w, st):
        if v is None:
            w.put("null")
        elif st.as_any:
            infer_json(v, w, st)
        else:
            self.inner.json(v, w, st)

    def key(self, v, st):
        return "None" if v is None else key_of(self.inner, st)(v, st)


_nothing = object()


class DefaultSerializer(Ser):
    __slots__ = ("inner", "value", "factory", "copy", "plain")
    name = "default"

    def __init__(self, schema, config, defs, build):
        self.factory = schema.get("default_factory")
        self.value = schema.get("default", _nothing)
        if self.factory is not None and self.value is not _nothing:
            raise SchemaError("'default' and 'default_factory' cannot be used together")
        if schema.get("default_factory_takes_data"):
            self.factory = None             # nothing to give it: there is no default to compare with
        self.copy = False
        try:
            hash(self.value)
        except Exception:
            self.copy = True
        self.inner = build(need(schema, "schema"), config, defs)
        self.plain = self.inner.plain

    def retry(self):
        return self.inner.retry()

    def default(self):
        if self.factory is not None:
            return self.factory(),
        if self.value is _nothing:
            return None
        return (deepcopy(self.value) if self.copy else self.value),

    def to_python(self, v, st):
        return infer_python(v, st) if st.as_any else self.inner.to_python(v, st)

    def json(self, v, w, st):
        json_of(self.inner, st)(v, w, st)

    def key(self, v, st):
        return key_of(self.inner, st)(v, st)


class JsonSerializer(Ser):
    __slots__ = ("inner",)
    name = "json"

    def __init__(self, schema, config, defs, build):
        s = schema.get("schema")
        self.inner = ANY if s is None else build(s, config, defs)

    def text(self, v, st):
        return write_json(json_of(self.inner, st), v, st)

    def to_python(self, v, st):
        return self.text(v, st) if st.round_trip else python_of(self.inner, st)(v, st)

    def json(self, v, w, st):
        if st.round_trip:
            w.string(self.text(v, st))
        else:
            json_of(self.inner, st)(v, w, st)

    def key(self, v, st):
        return self.text(v, st) if st.round_trip else infer_key(v, st)


class JsonOrPython(Ser):
    __slots__ = ("in_json", "in_python", "name")

    def __init__(self, schema, config, defs, build):
        need(schema, "json_schema"), need(schema, "python_schema")
        self.in_json = build(schema["json_schema"], config, defs)
        self.in_python = build(schema["python_schema"], config, defs)
        self.name = f"json-or-python[json={self.in_json.get_name()}, python={self.in_python.get_name()}]"

    def to_python(self, v, st):
        return python_of(self.in_python, st)(v, st)

    def json(self, v, w, st):
        json_of(self.in_json, st)(v, w, st)

    def key(self, v, st):
        return key_of(self.in_json, st)(v, st)


class LiteralSerializer(Ser):
    __slots__ = ("ints", "strings", "others", "name")

    def __init__(self, schema, config, defs):
        expected = need(schema, "expected")
        if not isinstance(expected, list):
            raise not_a(expected, "list")
        if not expected:
            raise SchemaError("`expected` should have length > 0")
        self.ints, self.strings, self.others = set(), set(), []
        for x in expected:
            i = None if isinstance(x, bool) else _index(x)
            if i is not None and is_i64(i):
                self.ints.add(i)
            elif isinstance(x, str):
                self.strings.add(str.__str__(x))
            else:
                self.others.append(x)
        self.name = f"literal[{','.join([repr(x) for x in expected])}]"

    def find(self, v, st):
        """The expected int or str the value is, MATCH for another expected one or without a check, else OTHER."""
        if not st.check:
            return MATCH
        if self.ints and not isinstance(v, bool):
            i = _index(v)
            if i is not None and i in self.ints:
                return i
        if self.strings and isinstance(v, str):
            s = str.__str__(v)
            s.encode()
            if s in self.strings:
                return s
        return MATCH if v in self.others else OTHER

    def to_python(self, v, st):
        x = self.find(v, st)
        if x is MATCH:
            return infer_python(v, st)
        if x is OTHER:
            return self.other(v, st)
        return x if st.json else v

    def json(self, v, w, st):
        x = self.find(v, st)
        if x is MATCH:
            infer_json(v, w, st)
        elif x is OTHER:
            self.other_json(v, w, st)
        elif type(x) is int:
            w.put(digits(x))
        else:
            w.string(x)

    def key(self, v, st):
        x = self.find(v, st)
        if x is MATCH:
            return infer_key(v, st)
        return self.other_key(v, st) if x is OTHER else str(x)


MATCH, OTHER = object(), object()


class EnumSerializer(Ser):
    __slots__ = ("cls", "inner")
    name = "enum"

    def __init__(self, schema, config, defs):
        t = schema.get("sub_type")
        if t not in (None, "int", "str", "float"):
            raise SchemaError("`sub_type` must be one of: 'int', 'str', 'float' or None")
        self.inner = None if t is None else IntSerializer() if t == "int" else StrSerializer() if t == "str" else FloatSerializer(inf_nan_of(config))
        self.cls = a_class(schema)

    def retry(self):
        return self.inner is not None and self.inner.retry()

    def to_python(self, v, st):
        if type(v) is not self.cls:
            return self.other(v, st)
        if not st.json:
            return v
        return infer_python(v.value, st) if self.inner is None else python_of(self.inner, st)(v.value, st)

    def json(self, v, w, st):
        if type(v) is not self.cls:
            self.other_json(v, w, st)
        else:
            (infer_json if self.inner is None else json_of(self.inner, st))(v.value, w, st)

    def key(self, v, st):
        if type(v) is not self.cls:
            return self.other_key(v, st)
        return infer_key(v.value, st) if self.inner is None else key_of(self.inner, st)(v.value, st)


class When:
    """when_used."""
    __slots__ = ("always", "only_json", "some")

    def __init__(self, schema, default):
        w = schema.get("when_used") or default
        if w not in ("always", "unless-none", "json", "json-unless-none"):
            raise SchemaError(f'Invalid value for `when_used`: "{w}"')
        self.always = w == "always"
        self.only_json = w.startswith("json")
        self.some = w.endswith("unless-none")

    def use(self, v, st):
        return self.always or not (self.only_json and not st.json or self.some and v is None)

    def use_json(self, v):
        return not (self.some and v is None)


class FormatSerializer(Ser):
    __slots__ = ("spec", "when")
    name = "format"

    def __init__(self, schema, spec):
        self.spec = spec
        self.when = When(schema, "json-unless-none")

    def text(self, v):
        try:
            return format(v, self.spec)
        except Exception as e:
            s = f"Error calling `format(value, {self.spec!r})`: {err_text(e)}"
        raise SerErr(TEXT, s)

    def out(self, v):
        try:
            return self.text(v)
        except SerErr as e:
            x = PydanticSerializationError(e.message)
        raise x

    def to_python(self, v, st):
        return self.out(v) if self.when.use(v, st) else v

    def json(self, v, w, st):
        if self.when.use_json(v):
            w.string(self.text(v))
        else:
            w.put("null")

    def key(self, v, st):
        return self.out(v) if self.when.use_json(v) else "None"


class ToStringSerializer(FormatSerializer):
    __slots__ = ()
    name = "to-string"

    def text(self, v):
        return str(v)

    def out(self, v):
        return str(v)

    def key(self, v, st):
        return lossy(str(v)) if self.when.use_json(v) else "None"


def make_format(schema, config, defs):
    s = need(schema, "formatting_string")
    if not isinstance(s, str):
        raise not_a(s, "str")
    return FormatSerializer(schema, s) if s else ToStringSerializer(schema, None)


# --- containers ---

def _items(schema, config, defs, build):
    s = schema.get("items_schema")
    return ANY if s is None else build(s, config, defs)


class ListSerializer(Ser):
    __slots__ = ("item", "filter", "name")
    word = "list"

    def __init__(self, schema, config, defs, build):
        self.item = _items(schema, config, defs, build)
        self.filter = filter_of(schema, True)
        self.name = f"{self.word}[{self.item.get_name()}]"

    def retry(self):
        return self.item.retry()

    def fits(self, v):
        return isinstance(v, list)

    def seq(self, v):
        return raw(list, v)

    def to_python(self, v, st):
        if not self.fits(v):
            return self.other(v, st)
        if self.whole(v, st) and all_plain(v, self.item.plain):
            return v[:]
        f = infer_python if st.as_any else self.item.to_python
        return self.done([f(x, st) for x in self.filter.items(self.seq(v), st, len(v))], v, st)

    def whole(self, v, st):
        """If the quick ways can be tried: a list with nothing to leave out."""
        return type(v) is list and all_plain is not None and self.item.plain and self.filter is EVERYTHING and st.include is None and st.exclude is None and not st.as_any

    def done(self, r, v, st):
        return r

    def json(self, v, w, st):
        if w.compact and self.fits(v) and self.whole(v, st):
            r = json_list(v, self.item.plain)
            if r is not None:
                w.put(r)
                return
        if w.compact and type(v) is list and self.filter is EVERYTHING and self.fits(v):
            t = self.item.model_table(st)
            if t is not None:
                r = json_models(v, *t, st.exclude_none)
                if r is not None:
                    w.put(r)
                    return
        if self.fits(v):
            put_seq(json_of(self.item, st), self.filter.items(self.seq(v), st, len(v)), w, st)
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return self.not_a_key(v, st, self.word)


class DequeSerializer(ListSerializer):
    __slots__ = ()
    word = "deque"

    def fits(self, v):
        return isinstance(v, deque)

    def seq(self, v):
        return iter(v)

    def done(self, r, v, st):
        return r if st.json else deque(r, v.maxlen)


class SetSerializer(Ser):
    __slots__ = ("item", "name", "cls")

    def __init__(self, schema, config, defs, build):
        self.cls = set if schema["type"] == "set" else frozenset
        self.item = _items(schema, config, defs, build)
        self.name = f"{self.cls.__name__}[{self.item.get_name()}]"

    def to_python(self, v, st):
        if not isinstance(v, self.cls):
            return self.other(v, st)
        f = python_of(self.item, st)
        r = [f(x, st) for x in raw(self.cls, v)]
        return r if st.json else self.cls(r)

    def json(self, v, w, st):
        if isinstance(v, self.cls):
            put_seq(json_of(self.item, st), raw(self.cls, v), w, st)
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        return self.not_a_key(v, st, self.cls.__name__)


class GeneratorSerializer(Ser):
    __slots__ = ("item", "filter")
    name = "generator"

    def __init__(self, schema, config, defs, build):
        self.item = _items(schema, config, defs, build)
        self.filter = filter_of(schema, True)

    def to_python(self, v, st):
        if not is_iterator(v):
            return self.other(v, st)
        f = python_of(self.item, st)
        if not st.json:
            return SerializationIterator(v, f, self.filter, st)
        return [f(x, st) for x in self.filter.items(v, st, None)]

    def json(self, v, w, st):
        if is_iterator(v):
            put_seq(json_of(self.item, st), self.filter.items(v, st, None), w, st)
        else:
            self.other_json(v, w, st)


class DictSerializer(Ser):
    __slots__ = ("keys", "values", "filter", "name", "word")
    cls = dict

    def __init__(self, schema, config, defs, build):
        k, x = schema.get("keys_schema"), schema.get("values_schema")
        self.keys = ANY if k is None else build(k, config, defs)
        self.values = ANY if x is None else build(x, config, defs)
        self.filter = filter_of(schema, False)
        self.word = schema["type"]
        self.name = f"{self.word}[{self.keys.get_name()}, {self.values.get_name()}]"

    def pairs(self, v):
        return raw_items(v)

    def to_python(self, v, st):
        if not isinstance(v, self.cls):
            return self.other(v, st)
        r = {}
        fk = (infer_key if st.as_any else self.keys.key) if st.json else python_of(self.keys, st)
        fx = python_of(self.values, st)
        if self.filter.plain and st.include is None and st.exclude is None:
            for k, x in self.pairs(v):
                k = fk(k, st)
                r[k] = fx(x, st)
        else:
            include, exclude = st.include, st.exclude
            for k, x in self.pairs(v):
                inside = self.filter.next(k, include, exclude)
                if inside is not None:
                    st.include = st.exclude = None
                    k = fk(k, st)
                    st.include, st.exclude = inside
                    r[k] = fx(x, st)
            st.include, st.exclude = include, exclude
        return r if self.cls is dict or st.json else self.cls(r)

    def json(self, v, w, st):
        if not isinstance(v, self.cls):
            self.other_json(v, w, st)
            return
        if w.compact and type(v) is dict and json_dict is not None and self.keys.plain == 16 and self.values.plain and self.filter is EVERYTHING and st.include is None and st.exclude is None and not st.as_any:
            r = json_dict(v, self.values.plain)
            if r is not None:
                w.put(r)
                return
        fk, fx = key_of(self.keys, st), json_of(self.values, st)
        include, exclude = st.include, st.exclude
        w.open("{")
        first = True
        for k, x in self.pairs(v):
            inside = ALL if self.filter.plain and include is None and exclude is None else self.filter.next(k, include, exclude)
            if inside is None:
                continue
            st.include, st.exclude = inside
            k = fk(k, st)
            w.put(w.nl if first else "," + w.nl)
            first = False
            w.string(k)
            w.put(w.colon)
            fx(x, w, st)
        st.include, st.exclude = include, exclude
        w.close("}", not first)

    def key(self, v, st):
        return self.not_a_key(v, st, self.word)


class CounterSerializer(DictSerializer):
    __slots__ = ()
    cls = Counter


class OrderedDictSerializer(DictSerializer):
    __slots__ = ()
    cls = OrderedDict

    def pairs(self, v):
        return v.items()


def make_frozendict(schema, config, defs, build):
    raise SchemaError("The `frozendict` builtin type is only available on Python 3.15 and above")


class TupleSerializer(Ser):
    __slots__ = ("items", "variadic", "filter", "name")

    def __init__(self, schema, config, defs, build):
        s = need(schema, "items_schema")
        if not isinstance(s, list):
            raise not_a(s, "list")
        self.items = [build(x, config, defs) for x in s]
        names = [x.get_name() for x in self.items]
        i = self.variadic = schema.get("variadic_item_index")
        if i is not None:
            names.insert(i + 1, "...")
        self.name = f"tuple[{', '.join(names)}]"
        self.filter = filter_of(schema, True)

    def retry(self):
        return True

    def fits(self, v, st):
        return isinstance(v, tuple)

    def parts(self, v, st):
        """Each item and its serializer, with the include and exclude of the item in the state."""
        v = v if type(v) is tuple else tuple(tuple.__iter__(v))
        n, items = len(v), self.items
        i = self.variadic
        if i is not None:
            pairs = zip(v, items[:i] + [items[i]] * max(n + 1 - len(items), 0) + items[i + 1:])
        elif st.check == STRICT and n != len(items):
            raise unexpected(f"Expected {len(items)} items, but got {n}")
        else:
            pairs = zip(v, items) if n <= len(items) else _and_more(v, items, st)
        include, exclude = st.include, st.exclude
        yield from self.filter.items(pairs, st, n)
        st.include, st.exclude = include, exclude
        if i is None and n < len(items):
            st.note("Unexpected too few items present in tuple")

    def to_python(self, v, st):
        if not self.fits(v, st):
            return self.other(v, st)
        r = [python_of(s, st)(x, st) for x, s in self.parts(v, st)]
        return r if st.json else tuple(r)

    def json(self, v, w, st):
        if self.fits(v, st):
            put_seq(_put_part, self.parts(v, st), w, st)
        else:
            self.other_json(v, w, st)

    def key(self, v, st):
        if not self.fits(v, st):
            return self.other_key(v, st)
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        r = ",".join([key_of(s, st)(x, st) for x, s in self.parts(v, st)])
        st.include, st.exclude = include, exclude
        return r


def _and_more(v, items, st):
    yield from zip(v, items)
    st.note("Unexpected extra items present in tuple")
    for x in v[len(items):]:
        yield x, ANY


def _put_part(part, w, st):
    x, s = part
    json_of(s, st)(x, w, st)


class NamedTupleSerializer(TupleSerializer):
    __slots__ = ("cls",)

    def __init__(self, schema, config, defs, build):
        self.cls = a_class(schema)
        self.name = schema.get("cls_name") or self.cls.__name__
        self.items = []
        for f in need(schema, "fields"):
            name, s = need(f, "name"), need(f, "schema")
            self.items.append(build_field(name, s, config, defs, build))
        self.variadic = None
        self.filter = filter_of(schema, True)

    def fits(self, v, st):
        return isinstance(v, tuple) and (st.check != STRICT or isinstance(v, self.cls))

    def parts(self, v, st):
        v = tuple(tuple.__iter__(v))
        n, items = len(v), self.items
        if st.check and n != len(items):
            raise unexpected(f"Expected {len(items)} items, but got {n}")
        include, exclude = st.include, st.exclude
        yield from self.filter.items(zip(v, items), st, n)
        st.include, st.exclude = include, exclude
        if n < len(items):
            st.note("Unexpected too few items present in named tuple")
        elif n > len(items):
            st.note("Unexpected extra items present in named tuple")


def build_field(name, schema, config, defs, build, what="Field"):
    try:
        return build(schema, config, defs)
    except Exception as e:
        s = f"{what} `{name}`:\n  {err_text(e)}"
    raise SchemaError(s)


# --- definitions ---

class DefinitionRef(Ser):
    __slots__ = ("slot", "again", "busy")
    name = "definition-ref"

    def __init__(self, slot):
        self.slot = slot
        self.again = None
        self.busy = False

    def retry(self):
        if self.again is None:
            if self.busy:
                return False
            self.busy = True
            try:
                self.again = self.slot.value.retry()
            finally:
                self.busy = False
        return self.again

    def model_table(self, st):
        return self.slot.value.model_table(st)

    def to_python(self, v, st):
        key = st.enter(v, id(self.slot))
        r = self.slot.value.to_python(v, st)
        del st.guard[key]
        return r

    def json(self, v, w, st):
        key = st.enter(v, id(self.slot))
        self.slot.value.json(v, w, st)
        del st.guard[key]

    def key(self, v, st):
        return self.slot.value.key(v, st)


def make_definitions(schema, config, defs, build):
    for s in need(schema, "definitions"):
        ref = need(s, "ref")
        defs.add(ref, build(s, config, defs))
    return build(need(schema, "schema"), config, defs)


def make_ref(schema, config, defs, build):
    return DefinitionRef(defs.get(need(schema, "schema_ref")))


# --- the table ---

def _one(s):
    return lambda schema, config, defs, build: s


def _leaf(make):
    return lambda schema, config, defs, build: make(schema, config, defs)


def _config(make):
    return lambda schema, config, defs, build: make(config)


TABLE = {
    "any": _one(ANY), "is-instance": _one(ANY), "is-subclass": _one(ANY), "callable": _one(ANY), "function-plain": _one(ANY),
    "none": _one(NoneSerializer()), "int": _one(IntSerializer()), "bool": _one(BoolSerializer()), "str": _one(StrSerializer()),
    "float": _config(lambda c: FloatSerializer(inf_nan_of(c))), "decimal": _one(NumberSerializer("decimal", Decimal)),
    "fraction": _one(NumberSerializer("fraction", Fraction)), "bytes": _config(lambda c: BytesSerializer(bytes_of(c))),
    "datetime": _config(lambda c: TimeSerializer("datetime", datetime, datetime_out, temporal_of(c))),
    "date": _config(lambda c: DateSerializer("date", date, date_out, temporal_of(c))),
    "time": _config(lambda c: TimeSerializer("time", time, time_out, temporal_of(c))),
    "timedelta": _config(lambda c: TimeSerializer("timedelta", timedelta, timedelta_out, timedelta_of(c))),
    "url": _one(TextSerializer("url", Url, str)), "multi-host-url": _one(TextSerializer("multi-host-url", MultiHostUrl, str)),
    "uuid": _one(TextSerializer("uuid", UUID, uuid_text)), "complex": _one(ComplexSerializer("complex", complex, complex_text)),
    "ellipsis": _one(EllipsisSerializer()), "missing-sentinel": MissingSerializer, "nullable": NullableSerializer, "default": DefaultSerializer,
    "json": JsonSerializer, "json-or-python": JsonOrPython, "literal": _leaf(LiteralSerializer), "enum": _leaf(EnumSerializer),
    "format": _leaf(make_format), "to-string": _leaf(lambda s, c, d: ToStringSerializer(s, None)), "list": ListSerializer, "deque": DequeSerializer,
    "set": SetSerializer, "frozenset": SetSerializer, "generator": GeneratorSerializer, "dict": DictSerializer, "counter": CounterSerializer,
    "ordered-dict": OrderedDictSerializer, "frozendict": make_frozendict, "tuple": TupleSerializer, "named-tuple": NamedTupleSerializer,
    "definitions": make_definitions, "definition-ref": make_ref,
}
