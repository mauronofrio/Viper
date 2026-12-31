"""SchemaSerializer, to_json, to_jsonable_python; the serializers of models, unions and functions."""
from ._build import Definitions, extra_behavior, need, option
from ._errors import (PydanticOmit, PydanticSerializationError, PydanticSerializationUnexpectedValue, SchemaError, not_a, safe_repr, union_unexpected)
from ._functions import function_name
from ._infer import SERIALIZER, call_serializer, infer_json, infer_key, infer_python, key_known, pydantic_serializer, raw_items
from ._input import err_text
from ._lookup import DICT, NOTHING, _attributes, alias_paths, get
from ._input import State as _Input
from ._models import a_class
from ._ser_state import (EVERYTHING, LAX, NONE, STRICT, SerErr, State, Writer, modes_from, modes_of, unexpected, warn_mode, write_json)
from ._ser_types import ANY, DictSerializer, ListSerializer, Ser, TimeSerializer, TABLE as SIMPLE, When, build_field, json_of, key_of, missing, python_of
from ._validators import prebuilt

try:
    from _accel import flat_items, json_fields, json_model, json_object, plain_fields, plain_object
except ImportError:                                # in CPython, for the tests
    flat_items = None


# --- the fields of models, dataclasses and typed dicts ---

class Field:
    __slots__ = ("key", "alias", "ser", "required", "by_alias", "exclude_if", "own")

    def __init__(self, key, alias, ser, required, by_alias, exclude_if):
        self.key = key
        self.alias = alias
        self.ser = ser
        self.required = required
        self.by_alias = by_alias
        self.exclude_if = exclude_if
        self.own = isinstance(ser, FunctionSerializer) and ser.of_field


def _named(f, st):
    """The key a field goes out with."""
    if f.alias is not None and (f.by_alias if st.by_alias is None else st.by_alias):
        return f.alias
    return f.key


def _left_out(v, st, exclude_if, absent):
    if (v is None and st.exclude_none) or v is absent:
        return True
    if exclude_if is None:
        return False
    r = exclude_if(v)
    if not isinstance(r, bool):
        raise not_a(r, "bool")
    return r


class Computed:
    __slots__ = ("fields",)

    def __init__(self, schema, config, defs, build):
        self.fields = []
        for s in schema.get("computed_fields") or ():
            name = need(s, "property_name")
            ser = build_field(name, need(s, "return_schema"), config, defs, build, "Computed field")
            self.fields.append(Field(name, s.get("alias") or name, ser, True, config.get("serialize_by_alias") if config else None, s.get("serialization_exclude_if")))


class FieldsSerializer(Ser):
    __slots__ = ("fields", "extra", "with_extra", "computed", "required", "tables", "simple")
    name = "general-fields"

    def __init__(self, fields, extra, with_extra, computed):
        self.fields = fields                # by name
        self.extra = extra                  # "none", "model": beside the fields, "dict": among them
        self.with_extra = with_extra
        self.computed = computed.fields
        self.required = len([f for f in fields.values() if f.required])
        self.tables = {}
        self.simple = flat_items is not None and extra != "dict" and not self.computed and all([f.ser is None or f.ser.plain and f.exclude_if is None for f in fields.values()])

    def table(self, st):
        """The plain fields and those left out, for json_fields and plain_fields."""
        t = self.tables.get(st.by_alias)
        if t is None:
            t = self.tables[st.by_alias] = {}
            for k, f in self.fields.items():
                if f.ser is None:
                    t[k] = -1, "", ""
                elif f.ser.plain and f.exclude_if is None:
                    name = _named(f, st)
                    w = Writer(None, False)
                    try:
                        w.string(name)
                    except UnicodeError:
                        continue
                    t[k] = f.ser.plain, w.text() + ":", name
        return t

    def run(self, v, w, st):
        more = None
        if self.extra != "model":
            fits = isinstance(v, dict)
            d = v
        else:
            fits = isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], dict) and (v[1] is None or isinstance(v[1], dict))
            if fits:
                d, more = v
        if not fits:
            return self.other(v, st) if w is None else self.other_json(v, w, st)
        if st.model is None:
            raise unexpected("No model found for fields serialization")
        if (self.simple and more is None and type(d) is dict and not st.check and st.include is None and st.exclude is None and not st.exclude_defaults and not st.as_any
                and (w is None or w.compact)):
            r = plain_object(d, self.table(st), st.exclude_none) if w is None else json_object(d, self.table(st), st.exclude_none)
            if r is not None:
                if w is None:
                    return r
                w.put(r)
                return
        return self.each(st.model, flat_items(d) if flat_items is not None and type(d) is dict else [x for p in raw_items(d) for x in p], () if more is None else raw_items(more), w, st)

    to_python = lambda self, v, st: self.run(v, None, st)

    def json(self, v, w, st):
        self.run(v, w, st)

    def key(self, v, st):
        return self.not_a_key(v, st, "fields")

    def each(self, model, flat, extras, w, st):
        absent = missing()
        out = Out(w)
        used = 0
        any_all = st.as_any
        include, exclude, outer = st.include, st.exclude, st.field_name
        free = include is None and exclude is None
        with_extra = ANY if self.with_extra is None or any_all else self.with_extra
        fields = self.fields
        table = None
        if flat_items is not None and free and not any_all and not st.check and not st.exclude_defaults and (w is None or w.compact):
            table = self.table(st)
        i = 0
        n = len(flat)
        while i < n:
            if table is not None:
                if w is None:
                    i = plain_fields(out.d, flat, i, table, st.exclude_none)
                else:
                    size = len(w.out)
                    i = json_fields(w.out, flat, i, table, out.first, st.exclude_none)
                    if len(w.out) > size:
                        out.first = False
                if i == n:
                    break
            item = key = flat[i]
            v = flat[i + 1]
            i += 2
            if type(key) is not str:
                if not isinstance(key, str):
                    raise not_a(key, "str")
                key = str.__str__(key)
            f = fields.get(key)
            if f is not None:
                if f.required:
                    used += 1
                ser = f.ser
                if ser is None:
                    continue
                if not free:
                    inside = EVERYTHING.next(item, include, exclude)
                    if inside is None:
                        continue
                if v is None or v is absent or f.exclude_if is not None:
                    if _left_out(v, st, f.exclude_if, absent):
                        continue
                if st.exclude_defaults:
                    d = ser.default()
                    if d is not None and bool(v == d[0]):
                        continue
                if any_all and not f.own:
                    ser = ANY
                st.field_name = f.key
                if not free:
                    st.include, st.exclude = inside
                k = f.key if f.alias is None else _named(f, st)
                if w is None:
                    out.d[k] = ser.to_python(v, st)
                else:
                    out.json(k, v, ser, st)
                st.include, st.exclude = include, exclude
                st.field_name = outer
                continue
            if self.extra == "dict":
                st.field_name = key
                self.one_more(key, v, with_extra, out, st, absent)
                st.field_name = outer
            elif st.check == STRICT:
                raise unexpected(f"Unexpected field `{key}`", key, type(model).__name__)
        if st.check and self.required > used:
            raise unexpected(f"Expected {self.required} fields but got {used}", st.field_name, type(model).__name__, model)
        for key, v in extras:
            if not isinstance(key, str):
                raise not_a(key, "str")
            self.one_more(key, v, with_extra, out, st, absent)
        if self.computed and not st.round_trip and not st.exclude_computed_fields:
            for f in self.computed:
                inside = EVERYTHING.key(f.key, st)
                if inside is None:
                    continue
                v = getattr(model, f.key)
                if _left_out(v, st, f.exclude_if, absent):
                    continue
                st.field_name = f.key
                st.include, st.exclude = inside
                out.add(_named(f, st), v, f.ser, st)
                st.include, st.exclude = include, exclude
                st.field_name = outer
        return out.end()

    def one_more(self, key, v, ser, out, st, absent):
        include, exclude = st.include, st.exclude
        inside = EVERYTHING.key(key, st)
        if inside is not None and not _left_out(v, st, None, absent):
            st.include, st.exclude = inside
            out.add(key, v, ser, st)
            st.include, st.exclude = include, exclude


class Out:
    """Where fields go: a dict, or JSON."""
    __slots__ = ("d", "w", "first")

    def __init__(self, w):
        self.w = w
        self.d = {}
        self.first = True
        if w is not None:
            w.open("{")

    def add(self, key, v, ser, st):
        if self.w is None:
            self.d[key] = ser.to_python(v, st)
        else:
            self.json(key, v, ser, st)

    def json(self, key, v, ser, st):
        w = self.w
        w.put(w.nl if self.first else "," + w.nl)
        self.first = False
        w.string(key)
        w.put(w.colon)
        ser.json(v, w, st)

    def end(self):
        if self.w is None:
            return self.d
        self.w.close("}", not self.first)


def _with_extra(schema, config, defs, build, allowed):
    s = schema.get("extras_schema")
    if s is None:
        return None
    if not allowed:
        raise SchemaError("extras_schema can only be used if extra_behavior=allow")
    return build(s, config, defs)


def _field(key, s, required, config, defs, build, label=None):
    by_alias = config.get("serialize_by_alias") if config else None
    if s.get("serialization_exclude") is True:
        return Field(key, None, None, required, by_alias, None)
    ser = build_field(key if label is None else label, need(s, "schema"), config, defs, build)
    return Field(key, s.get("serialization_alias"), ser, required, by_alias, s.get("serialization_exclude_if"))


def _dict_need(schema, key):
    d = need(schema, key)
    if not isinstance(d, dict):
        raise not_a(d, "dict")
    return d


def make_model_fields(schema, config, defs, build):
    allow = extra_behavior(schema, config, "ignore") == "allow"
    fields = _dict_need(schema, "fields")
    more = _with_extra(schema, config, defs, build, allow)
    fields = {k: _field(k, s, True, config, defs, build) for k, s in fields.items()}
    return FieldsSerializer(fields, "model" if allow else "none", more, Computed(schema, config, defs, build))


def make_dataclass_args(schema, config, defs, build):
    items = need(schema, "fields")
    allow = extra_behavior(schema, config, "ignore") == "allow"
    fields = {}
    for i, s in enumerate(items):
        name = need(s, "name")
        if not s.get("init_only"):
            fields[name] = _field(name, s, True, config, defs, build, i)
    return FieldsSerializer(fields, "dict" if allow else "none", None, Computed(schema, config, defs, build))


class TypedDictSerializer(Ser):
    __slots__ = ("inner",)
    name = "typed-dict"

    def __init__(self, schema, config, defs, build):
        total = option(schema, config, "total", "typed_dict_total")
        total = True if total is None else total
        allow = extra_behavior(schema, config, "ignore") == "allow"
        fields = _dict_need(schema, "fields")
        more = _with_extra(schema, config, defs, build, allow)
        fields = {k: _field(k, s, s.get("required", total), config, defs, build) for k, s in fields.items()}
        self.inner = FieldsSerializer(fields, "dict" if allow else "none", more, Computed(schema, config, defs, build))

    def to_python(self, v, st):
        old, st.model = st.model, v
        r = self.inner.run(v, None, st)
        st.model = old
        return r

    def json(self, v, w, st):
        old, st.model = st.model, v
        self.inner.run(v, w, st)
        st.model = old


class ModelSerializer(Ser):
    __slots__ = ("cls", "inner", "extra", "root", "name", "own")

    def __init__(self, schema, config, defs, build):
        config = schema.get("config")
        self.cls = a_class(schema)
        self.inner = build(need(schema, "schema"), config, defs)
        self.root = bool(schema.get("root_model"))
        self.name = self.cls.__name__
        self.extra = extra_behavior(schema, config, "ignore") == "allow"
        self.own = isinstance(self.inner, FunctionSerializer) and self.inner.of_field

    def retry(self):
        return True

    def fits(self, v, st):
        return type(v) is self.cls if st.check == STRICT else isinstance(v, self.cls)

    def model_table(self, st):
        f = self.inner
        if (type(f) is FieldsSerializer and f.simple and not self.root and not self.extra and not st.check and st.include is None and st.exclude is None
                and not st.exclude_defaults and not st.exclude_unset and not st.as_any):
            return self.cls, f.table(st)

    def run(self, v, w, st):
        if self.root:
            if not self.fits(v, st):
                return self.other(v, st) if w is None else self.other_json(v, w, st)
            inner = v.root
            ser = ANY if st.as_any and not self.own else self.inner
            model, name = st.model, st.field_name
            st.model, st.field_name = v, "root"
            r = ser.to_python(inner, st) if w is None else ser.json(inner, w, st)
            st.model, st.field_name = model, name
            return r
        if st.check:
            d = v.__dict__ if self.fits(v, st) else None
        else:
            d = getattr(v, "__dict__", None)
        if d is None:
            return self.other(v, st) if w is None else self.other_json(v, w, st)
        if not isinstance(d, dict):
            raise not_a(d, "dict")
        if st.exclude_unset:
            there = v.__pydantic_fields_set__
            if not isinstance(there, set):
                raise not_a(there, "set")
            absent = [k for k in d if k not in there]
            if absent:
                d = dict(d)
                for k in absent:
                    d[k] = missing()
        inner = (d, v.__pydantic_extra__) if self.extra else d
        old, st.model = st.model, v
        r = self.inner.to_python(inner, st) if w is None else self.inner.json(inner, w, st)
        st.model = old
        return r

    def to_python(self, v, st):
        return self.run(v, None, st)

    def json(self, v, w, st):
        self.run(v, w, st)

    def key(self, v, st):
        if self.fits(v, st) if st.check else _has(v, "__dict__"):
            return key_known("serializable", v, st)
        return self.other_key(v, st)


def _has(v, name):
    return getattr(v, name, NOTHING) is not NOTHING


class DataclassSerializer(Ser):
    __slots__ = ("cls", "inner", "fields", "name")

    def __init__(self, schema, config, defs, build):
        self.cls = a_class(schema)
        self.inner = build(need(schema, "schema"), schema.get("config"), defs)
        self.fields = list(need(schema, "fields"))
        self.name = self.cls.__name__

    def retry(self):
        return True

    def fits(self, v, st):
        if not st.check:
            return _has(v, "__dataclass_fields__")
        return type(v) is self.cls if st.check == STRICT else isinstance(v, self.cls)

    def run(self, v, w, st):
        if not self.fits(v, st):
            return self.other(v, st) if w is None else self.other_json(v, w, st)
        old, st.model = st.model, v
        ser = self.inner
        if type(ser) is FieldsSerializer:
            r = ser.each(v, [x for f in self.fields for x in (f, getattr(v, f))], (), w, st)
        else:
            d = {f: getattr(v, f) for f in self.fields}
            r = ser.to_python(d, st) if w is None else ser.json(d, w, st)
        st.model = old
        return r

    def to_python(self, v, st):
        return self.run(v, None, st)

    def json(self, v, w, st):
        self.run(v, w, st)

    def key(self, v, st):
        return key_known("dataclass", v, st) if self.fits(v, st) else self.other_key(v, st)


class Polymorphic(Ser):
    """Around the serializer of a class: an instance of a subclass may use its own."""
    __slots__ = ("cls", "inner", "enabled")

    def __init__(self, cls, inner, enabled):
        self.cls = cls
        self.inner = inner
        self.enabled = enabled

    def get_name(self):
        return self.inner.get_name()

    def retry(self):
        return self.inner.retry()

    def its_own(self, v, st):
        if (self.enabled if st.polymorphic is None else st.polymorphic) and st.check != STRICT and type(v) is not self.cls and isinstance(v, self.cls):
            return pydantic_serializer(v)

    def to_python(self, v, st):
        s = self.its_own(v, st)
        return self.inner.to_python(v, st) if s is None else call_serializer(s, v, st, None)

    def model_table(self, st):
        return self.inner.model_table(st)

    def json(self, v, w, st):
        t = self.inner.model_table(st) if w.compact else None
        if t is not None:
            r = json_model(v, *t, st.exclude_none)
            if r is not None:
                w.put(r)
                return
        s = self.its_own(v, st)
        if s is None:
            self.inner.json(v, w, st)
        else:
            call_serializer(s, v, st, w)

    def key(self, v, st):
        return key_of(self.inner, st)(v, st)


# --- unions ---

class UnionSerializer(Ser):
    __slots__ = ("choices", "name", "again", "plain")
    word = "Union"

    def __init__(self, choices):
        self.choices = choices
        self.name = f"{self.word}[{', '.join([c.get_name() for c in choices])}]"
        self.again = None
        self.plain = 0
        if type(self) is UnionSerializer and all([c.plain or isinstance(c, (ListSerializer, DictSerializer, TimeSerializer, ModelSerializer)) for c in choices]):
            for c in choices:
                self.plain |= c.plain

    def retry(self):
        if self.again is None:
            r = any([c.retry() for c in self.choices])
            self.again = r
        return self.again

    def first(self, v, st, pick, choices):
        """What the first choice that takes the value gives, else NOTHING."""
        mark = st.mark()
        errors = []
        st.check = st.check or STRICT
        for c in choices:
            try:
                r = pick(c, st)(v, st)
                st.check = mark[5]
                return r
            except Exception as e:
                errors.append(e)
                st.reset(mark)
                st.check = st.check or STRICT
        st.check = mark[5]
        if st.check:
            raise union_unexpected(errors)
        if self.retry():
            for c in choices:
                st.check = LAX
                try:
                    r = pick(c, st)(v, st)
                    st.check = NONE
                    return r
                except Exception:
                    st.reset(mark)
        for e in errors:
            self.warn(e, st)
        return NOTHING

    def warn(self, e, st):
        if isinstance(e, PydanticSerializationUnexpectedValue):
            st.add_warning(e)
        else:
            st.note(err_text(e))

    def pick(self, v, st, pick):
        return self.first(v, st, pick, self.choices)

    def to_python(self, v, st):
        r = self.pick(v, st, python_of)
        return infer_python(v, st) if r is NOTHING else r

    def json(self, v, w, st):
        r = self.pick(v, st, python_of)
        if r is NOTHING:
            infer_json(v, w, st)
            return
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        infer_json(r, w, st)
        st.include, st.exclude = include, exclude

    def key(self, v, st):
        r = self.pick(v, st, key_of)
        return infer_key(v, st) if r is NOTHING else r


_plain = _Input()


class TaggedUnionSerializer(UnionSerializer):
    __slots__ = ("paths", "function", "lookup")
    word = "TaggedUnion"

    def __init__(self, choices, discriminator, tags):
        UnionSerializer.__init__(self, choices)
        self.paths, self.function = discriminator
        self.lookup = dict(zip(tags, choices))

    def tag(self, v):
        """What tells the choice, NOTHING if it is not there."""
        if self.function is not None:
            try:
                return self.function(v)
            except Exception:
                return NOTHING
        for p in self.paths:
            try:
                r = get(DICT, v, p, _plain) if isinstance(v, dict) else _attributes(v, p)
            except Exception:
                continue
            if r is not NOTHING:
                return r
        return NOTHING

    def pick(self, v, st, pick):
        t = self.tag(v)
        c = None if t is NOTHING else self.lookup.get(t)
        if c is None:
            if not st.check:
                st.add_warning(unexpected("Defaulting to left to right union serialization - failed to get discriminator value for tagged union serialization",
                                          None, None, v))
            return self.first(v, st, pick, self.choices)
        mark = st.mark()
        st.check = st.check or STRICT
        try:
            r = pick(c, st)(v, st)
            st.check = mark[5]
            return r
        except Exception as e:
            error = e
        st.reset(mark)
        if st.check:
            raise error
        if self.retry():
            st.check = LAX
            try:
                r = pick(c, st)(v, st)
                st.check = NONE
                return r
            except Exception:
                st.reset(mark)
        self.warn(error, st)
        return NOTHING


def _choices(choices):
    if not choices:
        raise SchemaError("One or more union choices required")
    return choices


def make_union(schema, config, defs, build):
    c = _choices([build(s[0] if isinstance(s, tuple) else s, config, defs) for s in need(schema, "choices")])
    return c[0] if len(c) == 1 else UnionSerializer(c)


def make_tagged_union(schema, config, defs, build):
    d = need(schema, "discriminator")
    d = (None, d) if callable(d) else (alias_paths(d), None)
    s = _dict_need(schema, "choices")
    c = _choices([build(x, config, defs) for x in s.values()])
    return c[0] if len(c) == 1 else TaggedUnionSerializer(c, d, list(s))


# --- functions of the user ---

def _without_function(schema):
    s = dict(schema)
    del s["serialization"]
    s.pop("ref", None)
    return s


class FunctionSerializer(Ser):
    """function-plain and function-wrap: inner is what the function wraps, or stands in for it when it is not used."""
    __slots__ = ("function", "word", "wraps", "inner", "result", "when", "of_field", "info", "name")

    def __init__(self, schema, config, defs, build, wraps):
        s = need(schema, "serialization")
        self.wraps = wraps
        self.function = need(s, "function")
        self.of_field = bool(s.get("is_field_serializer"))
        self.info = bool(s.get("info_arg"))
        self.word = function_name(self.function)
        self.inner = None
        result = s.get("return_schema")
        if wraps:
            inner = s.get("schema")
            self.inner = build(_without_function(schema) if inner is None else inner, config, defs)
        self.result = ANY if result is None else build(result, config, defs)
        self.when = When(s, "always")
        if not wraps and not self.when.always:
            self.inner = build(_without_function(schema), config, defs)
        self.name = f"wrap_function[{self.word}, {self.inner.get_name()}]" if wraps else f"plain_function[{self.word}]"

    def retry(self):
        return self.inner is not None and self.inner.retry() or self.result.retry()

    def call(self, v, st):
        """What the function gives; NOTHING if it failed and the value goes out as it is."""
        try:
            args = [v]
            if self.wraps:
                args.append(SerializationCallable(self.inner, st))
            if self.of_field:
                if st.model is None:
                    raise RuntimeError(f"Function {'wrap' if self.wraps else 'plain'} serializer expected to be run inside the context of a model field"
                                       " but no model was found")
                args.insert(0, st.model)
            if self.info:
                args.append(SerializationInfo(st, self.of_field))
            return self.function(*args)
        except PydanticSerializationUnexpectedValue as e:
            if st.check:
                raise
            st.add_warning(e)
            return NOTHING
        except PydanticSerializationError as e:
            x, cause = PydanticSerializationError(str(e)), None
        except RecursionError:
            x, cause = PydanticSerializationError(f"Error calling function `{self.word}`: RecursionError"), None
        except Exception as e:
            x, cause = PydanticSerializationError(f"Error calling function `{self.word}`: {err_text(e)}"), e
        if cause is not None:
            raise x from cause
        raise x

    def to_python(self, v, st):
        if not self.when.use(v, st):
            return python_of(self.inner, st)(v, st)
        r = self.call(v, st)
        if r is NOTHING:
            return infer_python(v, st)
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        r = python_of(self.result, st)(r, st)
        st.include, st.exclude = include, exclude
        return r

    def json(self, v, w, st):
        if not self.when.use(v, st):
            json_of(self.inner, st)(v, w, st)
            return
        r = self.call(v, st)
        if r is NOTHING:
            infer_json(v, w, st)
            return
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        json_of(self.result, st)(r, w, st)
        st.include, st.exclude = include, exclude

    def key(self, v, st):
        if not self.when.use(v, st):
            return key_of(self.inner, st)(v, st)
        r = self.call(v, st)
        if r is NOTHING:
            return infer_key(v, st)
        include, exclude = st.include, st.exclude
        st.include = st.exclude = None
        r = key_of(self.result, st)(r, st)
        st.include, st.exclude = include, exclude
        return r


class SerializationCallable:
    """What a wrap function gets to serialize the value the usual way."""
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_serializer", "_state")

    def __init__(self, serializer, st):
        self._serializer = serializer
        self._state = st.copy()

    def __call__(self, value, index_key=None):
        st = self._state.copy()
        if index_key is not None:
            i = index_key.__index__() if hasattr(type(index_key), "__index__") else -1
            if i >= 0:
                inside = EVERYTHING.at(i, st)
            elif isinstance(index_key, (str, int)):
                inside = EVERYTHING.key(index_key, st)
            else:
                raise TypeError(f"'index_key' is expected to be an integer or a string, got '{safe_repr(index_key)}'")
            if inside is None:
                raise PydanticOmit()
            st.include, st.exclude = inside
        r = self._serializer.to_python(value, st)
        st.finish()
        return r

    def __repr__(self):
        return f"SerializationCallable(serializer={self._serializer.get_name()})"

    __str__ = __repr__


class SerializationInfo:
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("include", "exclude", "context", "mode", "by_alias", "exclude_unset", "exclude_defaults", "exclude_none", "exclude_computed_fields",
                 "round_trip", "_field_name", "serialize_as_any", "polymorphic_serialization")

    def __init__(self, st, of_field):
        if of_field and st.field_name is None:
            raise RuntimeError("Model field context expected for field serialization info but no model field was found")
        self.include = st.include
        self.exclude = st.exclude
        self.context = st.context
        self.mode = st.mode
        self.by_alias = st.by_alias
        self.exclude_unset = st.exclude_unset
        self.exclude_defaults = st.exclude_defaults
        self.exclude_none = st.exclude_none
        self.exclude_computed_fields = st.exclude_computed_fields
        self.round_trip = st.round_trip
        self._field_name = st.field_name if of_field else None
        self.serialize_as_any = st.as_any
        self.polymorphic_serialization = st.polymorphic

    def mode_is_json(self):
        return self.mode == "json"

    @property
    def field_name(self):
        if self._field_name is None:
            raise AttributeError("No attribute named 'field_name'")
        return self._field_name

    @property
    def __dict__(self):
        d = {k: x for k, x in (("include", self.include), ("exclude", self.exclude), ("context", self.context)) if x is not None}
        for k in SHOWN:
            d[k] = getattr(self, k)
        return d

    def __repr__(self):
        flags = "".join([f", {k}={bool(getattr(self, k))}" for k in SHOWN[1:]])
        return f"SerializationInfo(include={self.include!r}, exclude={self.exclude!r}, context={self.context!r}, mode='{self.mode}'{flags})"

    __str__ = __repr__


SHOWN = ("mode", "by_alias", "exclude_unset", "exclude_defaults", "exclude_none", "exclude_computed_fields", "round_trip", "serialize_as_any")


# --- the build ---

def _inside(key):
    return lambda schema, config, defs, build: build(need(schema, key), config, defs)


def _last_step(schema, config, defs, build):
    return build(need(schema, "steps")[-1], config, defs)


def _call(schema, config, defs, build):
    s = schema.get("return_schema")
    return ANY if s is None else build(s, config, defs)


def _arguments(schema, config, defs, build):
    raise SchemaError("`arguments` validators require a custom serializer")


TABLE = {
    **SIMPLE, "chain": _last_step, "custom-error": _inside("schema"), "call": _call, "lax-or-strict": _inside("strict_schema"), "arguments": _arguments,
    "function-before": _inside("schema"), "function-after": _inside("schema"), "function-wrap": _inside("schema"), "model-fields": make_model_fields,
    "dataclass-args": make_dataclass_args, "typed-dict": TypedDictSerializer, "model": ModelSerializer, "dataclass": DataclassSerializer,
    "union": make_union, "tagged-union": make_tagged_union,
}


def build(schema, config, defs):
    if not isinstance(schema, dict):
        raise not_a(schema, "dict")
    s = _build(schema, config, defs)
    if need(schema, "type") in ("model", "dataclass"):
        c = schema.get("config")
        return Polymorphic(a_class(schema), s, bool(c and c.get("polymorphic_serialization")))
    return s


def _build(schema, config, defs):
    s = schema.get("serialization")
    if s is not None:
        if not isinstance(s, dict):
            raise not_a(s, "dict")
        t = s.get("type")
        if t in ("function-plain", "function-wrap"):
            try:
                return FunctionSerializer(schema, config, defs, build, t == "function-wrap")
            except Exception as e:
                x = SchemaError(f"Error building `{t}` serializer:\n  {err_text(e)}")
            raise x
        if t not in (None, "include-exclude-sequence", "include-exclude-dict", "base64"):
            return build(s, config, defs)
    kind = need(schema, "type")
    if defs.prebuilt:
        p = prebuilt(kind, schema, "__pydantic_serializer__")
        if isinstance(p, SchemaSerializer):
            inner = p._serializer
            if type(inner) is Polymorphic:
                inner = inner.inner
            if not (isinstance(inner, FunctionSerializer) and inner.wraps):
                return p._serializer
    make = TABLE.get(kind)
    if make is None:
        raise SchemaError(f"Unknown serialization schema type: `{kind}`")
    try:
        return make(schema, config, defs, build)
    except Exception as e:
        x = SchemaError(f"Error building `{kind}` serializer:\n  {err_text(e)}")
    raise x


class SchemaSerializer:
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_serializer", "_slots", "_modes", "_schema", "_config", "__weakref__")

    def __new__(cls, schema, config=None, _use_prebuilt=True):
        self = object.__new__(cls)
        defs = Definitions(_use_prebuilt)
        self._serializer = build(schema, config, defs)
        self._slots = defs.finish()
        self._modes = modes_of(config)
        self._schema = schema
        self._config = config or None
        return self

    def to_python(self, value, *, mode=None, include=None, exclude=None, by_alias=None, exclude_unset=False, exclude_defaults=False, exclude_none=False,
                  exclude_computed_fields=False, round_trip=False, warnings=True, fallback=None, serialize_as_any=False, polymorphic_serialization=None,
                  context=None):
        st = State(self._modes, warn_mode(warnings), "python" if mode is None else mode, by_alias, exclude_unset, exclude_defaults, exclude_none,
                   exclude_computed_fields, round_trip, False, fallback, serialize_as_any, polymorphic_serialization, context, include, exclude)
        r = python_of(self._serializer, st)(value, st)
        st.finish()
        return r

    def to_json(self, value, *, indent=None, ensure_ascii=False, include=None, exclude=None, by_alias=None, exclude_unset=False, exclude_defaults=False,
                exclude_none=False, exclude_computed_fields=False, round_trip=False, warnings=True, fallback=None, serialize_as_any=False,
                polymorphic_serialization=None, context=None):
        st = State(self._modes, warn_mode(warnings), "json", by_alias, exclude_unset, exclude_defaults, exclude_none, exclude_computed_fields, round_trip,
                   False, fallback, serialize_as_any, polymorphic_serialization, context, include, exclude)
        r = write_json(json_of(self._serializer, st), value, st, indent, ensure_ascii).encode()
        st.finish()
        return r

    def __reduce__(self):
        return type(self), (self._schema, self._config, False)

    def __repr__(self):
        return f"SchemaSerializer(serializer={self._serializer!r}, definitions={[s.value for s in self._slots.values()]!r})"


SERIALIZER.append(SchemaSerializer)


def to_json(value, *, indent=None, ensure_ascii=False, include=None, exclude=None, by_alias=True, exclude_none=False, round_trip=False,
            timedelta_mode="iso8601", temporal_mode="iso8601", bytes_mode="utf8", inf_nan_mode="constants", serialize_unknown=False, fallback=None,
            serialize_as_any=False, polymorphic_serialization=None, context=None):
    st = State(modes_from(timedelta_mode, temporal_mode, bytes_mode, inf_nan_mode), 0, "json", by_alias, False, False, exclude_none, False, round_trip,
               serialize_unknown, fallback, serialize_as_any, polymorphic_serialization, context, include, exclude)
    return write_json(infer_json, value, st, indent, ensure_ascii).encode()


def to_jsonable_python(value, *, include=None, exclude=None, by_alias=True, exclude_none=False, round_trip=False, timedelta_mode="iso8601",
                       temporal_mode="iso8601", bytes_mode="utf8", inf_nan_mode="constants", serialize_unknown=False, fallback=None, serialize_as_any=False,
                       polymorphic_serialization=None, context=None):
    st = State(modes_from(timedelta_mode, temporal_mode, bytes_mode, inf_nan_mode), 0, "json", by_alias, False, False, exclude_none, False, round_trip,
               serialize_unknown, fallback, serialize_as_any, polymorphic_serialization, context, include, exclude)
    return infer_python(value, st)


def error_json(rows, indent):
    """ValidationError.json()."""
    st = State(modes_from("iso8601", "iso8601", "utf8", "constants"), 0, "json", None, False, False, False, False, False, True, None, False, None, None, None, None)
    w = Writer(indent, False)
    w.open("[")
    first = True
    try:
        for row in rows:
            w.put(w.nl if first else "," + w.nl)
            first = False
            out = Out(w)
            for k, x in row.items():
                out.json(k, x, ANY, st)
            out.end()
        w.close("]", not first)
        return w.text()
    except SerErr as e:
        s = e.message
    except Exception as e:
        s = err_text(e)
    raise ValueError(f"Error serializing ValidationError to JSON: {s}")
