"""The validators of models and unions."""
from ._base import PydanticUndefined
from ._build import need, option
from ._errors import SchemaError, Omit, ValError, bad, loc_item, not_a
from ._fields import ModelFieldsValidator, find
from ._functions import converted, raised
from ._input import State
from ._lookup import alias_paths, model_source, path_text, way_of, whole
from ._containers import DictValidator, ListValidator
from ._simple import DateTimeValidator, DateValidator, TimeDeltaValidator, TimeValidator, Validator
from ._strings import Lookup
from ._wrappers import custom_error

try:
    from _accel import is_plain, plain_model
except ImportError:                                # in CPython, for the tests
    is_plain = plain_model = None

_set = object.__setattr__
NEVER_EXACT = ListValidator, DictValidator, DateValidator, TimeValidator, DateTimeValidator, TimeDeltaValidator      # with a plain value


def a_class(schema):
    c = need(schema, "cls")
    if not isinstance(c, type):
        raise not_a(c, "type")
    return c


class Revalidate:
    """When an instance is validated again."""
    __slots__ = ("mode",)

    def __init__(self, schema, config):
        m = option(schema, config, "revalidate_instances") or "never"
        if m not in ("always", "never", "subclass-instances"):
            raise SchemaError(f"Invalid revalidate_instances value: {m}")
        self.mode = m

    def wanted(self, v, cls):
        return self.mode == "always" or self.mode != "never" and type(v) is not cls


class ModelValidator(Validator):
    __slots__ = ("revalidate", "inner", "cls", "origin", "post_init", "frozen", "custom_init", "root", "name", "quick")

    def __init__(self, schema, config, defs, build):
        config = schema.get("config")
        self.quick = None
        self.cls = a_class(schema)
        self.origin = schema.get("generic_origin")
        self.inner = build(need(schema, "schema"), config, defs)
        self.name = self.cls.__name__
        self.revalidate = Revalidate(schema, config)
        self.post_init = schema.get("post_init")
        self.frozen, self.custom_init, self.root = (bool(schema.get(k)) for k in ("frozen", "custom_init", "root_model"))

    def get_name(self):
        return self.name

    def is_quick(self):
        """Whether plain_model can make the instances: only fields with plain values, and nothing of the user's to call."""
        f = self.inner
        self.quick = (plain_model is not None and type(f) is ModelFieldsValidator and f.extra == "ignore" and not self.root and not self.custom_init and self.post_init is None
                      and self.cls.__new__ is object.__new__ and not getattr(self.cls, "__abstractmethods__", None) and all([x.validator.plain for x in f.fields]))
        return self.quick

    def validate(self, v, st):
        me = st.self_instance
        if type(v) is dict and me is None and (self.is_quick() if self.quick is None else self.quick) and st.extra is None and (st.kind == 0 or st.kind == 1 and st.exact <= 1):
            f = self.inner
            r = plain_model(self.cls, v, f.rows(way_of(st, f.by_alias, f.by_name)))
            if r is not None:
                st.partial = 0
                st.floor(1)
                st.fields_set_count = (st.fields_set_count or 0) + r[1]
                return r[0]
        if me is not None:
            st.self_instance = None
            try:
                return self.fill(me, v, None, st)
            finally:
                st.self_instance = me
        if st.kind == 0:
            again = False
            if isinstance(v, self.cls):
                if not self.revalidate.wanted(v, self.cls):
                    return v
                again = True
            elif self.origin is not None and isinstance(v, self.origin):
                again = True
            if again:
                there = v.__pydantic_fields_set__
                if self.root:
                    return self.construct(v.root, there, st)
                d = v.__dict__
                more = v.__pydantic_extra__
                if more is not None:
                    d = dict(d)
                    d.update(more)
                return self.construct(d, there, st)
        st.floor(1)
        return self.construct(v, None, st)

    def construct(self, v, there, st):
        if self.custom_init and isinstance(v, dict):
            try:
                return self.cls(**whole(v, st))
            except Exception as e:
                r = converted(e, v)
                if r is e:
                    raise
            raise r
        return self.fill(None, v, there, st)

    def fill(self, me, v, there, st):
        """Validates the fields and puts them in the instance, a new one if me is None."""
        cls = self.cls
        if self.root:
            old = st.field_name
            st.field_name = "root"
            try:
                r = self.inner.validate(v, st)
            finally:
                st.field_name = old
            if me is None:
                me = cls.__new__(cls)
            _set(me, "__pydantic_fields_set__", set() if v is PydanticUndefined and st.kind == 0 else {"root"})
            _set(me, "root", r)
        else:
            fields, more, names = self.inner.validate(v, st)
            if me is None:
                me = cls.__new__(cls)
            _set(me, "__dict__", fields)
            _set(me, "__pydantic_extra__", more)
            _set(me, "__pydantic_private__", None)
            _set(me, "__pydantic_fields_set__", names if there is None else there)
        if self.post_init is None:
            return me
        try:
            getattr(me, self.post_init)(st.context)
            return me
        except Exception as e:
            r = converted(e, v)
            if r is e:
                raise
        raise r

    def validate_assignment(self, model, name, value, st):
        if self.frozen:
            raise bad("frozen_instance", value)
        if self.root:
            if name != "root":
                raise bad("no_such_attribute", value, {"attribute": name}).outer(name)
            old = st.field_name
            st.field_name = "root"
            try:
                _set(model, "root", self.inner.validate(value, st))
            finally:
                st.field_name = old
            return model
        d = dict(model.__dict__)
        more = model.__pydantic_extra__
        if isinstance(more, dict):
            d.update(more)
        d[name] = value
        fields, more, names = self.inner.validate_assignment(d, name, value, st)
        there = getattr(model, "__pydantic_fields_set__", None)
        if there is not None:
            there.update(names)
        _set(model, "__dict__", fields)
        _set(model, "__pydantic_extra__", more)
        return model


# --- unions ---

class UnionValidator(Validator):
    __slots__ = ("smart", "choices", "error", "name", "direct")

    def __init__(self, choices, smart, error):
        self.choices = choices
        self.smart = smart
        self.error = error
        self.name = f"union[{','.join(self.label(c) for c in choices)}]"
        self.direct = 0                     # the exact types that a choice takes as they are, after others that can't
        for c, _ in choices if smart and is_plain is not None else ():
            if not c.plain and not isinstance(c, NEVER_EXACT) and not (type(c) is ModelValidator and not c.root and type(c.inner) is ModelFieldsValidator and not c.inner.attributes):
                break
            self.direct |= c.plain

    def label(self, choice):
        return choice[0].get_name() if choice[1] is None else choice[1]

    def get_name(self):
        return self.name

    def failed(self, errors, v):
        if self.error is not None:
            return raised(self.error, v)
        lines = []
        for c, e in errors:
            lines.extend(e.outer(self.label(c)).lines)
        return ValError(lines)

    def validate(self, v, st):
        if self.direct and st.kind < 2 and not st.from_attributes and is_plain(v, self.direct if st.kind == 0 else self.direct & 15):
            return v
        errors = []
        if not self.smart:
            for c in self.choices:
                try:
                    return c[0].validate(v, st)
                except ValError as e:
                    errors.append((c, e))
            raise self.failed(errors, v)
        exact, count = st.exact, st.fields_set_count
        best = None
        omit = False
        for c in self.choices:
            st.exact = 2
            st.fields_set_count = None
            try:
                r = c[0].validate(v, st)
            except Omit:
                omit = omit or best is None
                continue
            except ValError as e:
                if best is None:
                    errors.append((c, e))
                continue
            x, n = st.exact, st.fields_set_count
            if x == 2 and n is None:
                st.exact, st.fields_set_count = exact, count
                return r
            if x < 0:
                x = 0
            if best is None or (best[2] < n if best[2] is not None and n is not None and best[2] != n else best[1] < x):
                best = r, x, n
        st.exact, st.fields_set_count = exact, count
        if best is not None:
            st.floor(best[1])
            if best[2] is not None:
                st.fields_set_count = (count or 0) + best[2]
            return best[0]
        if omit:
            raise Omit
        raise self.failed(errors, v)


def make_union(schema, config, defs, build):
    choices = []
    for c in need(schema, "choices"):
        label = None
        if isinstance(c, tuple):
            c, label = c[0], str(c[1])
        choices.append((build(c, config, defs), label))
    m = schema.get("mode") or "smart"
    if m not in ("smart", "left_to_right"):
        raise SchemaError(f"Invalid union mode: `{m}`, expected `smart` or `left_to_right`")
    if not choices:
        raise SchemaError("One or more union choices required")
    if len(choices) == 1 and schema.get("auto_collapse", True):
        return choices[0][0]
    return UnionValidator(choices, m == "smart", custom_error(schema))


class TaggedUnionValidator(Validator):
    __slots__ = ("paths", "function", "text", "lookup", "attributes", "error", "tags", "name")

    def __init__(self, schema, config, defs, build):
        d = need(schema, "discriminator")
        self.paths = self.function = None
        if callable(d):
            self.function = d
            self.text = d.__name__ + "()"
        else:
            self.paths = alias_paths(d)
            self.text = " | ".join(path_text(p) for p in self.paths)
        c = [(k, build(s, config, defs)) for k, s in need(schema, "choices").items()]
        self.tags = ", ".join(repr(k) for k, _ in c)
        self.name = f"tagged-union[{','.join(v.get_name() for _, v in c)}]"
        self.lookup = Lookup(c)
        self.attributes = option(schema, config, "from_attributes") is not False
        self.error = custom_error(schema)

    def get_name(self):
        return self.name

    def validate(self, v, st):
        if self.function is None:
            how, d = model_source(v, bool(st.strict), self.attributes if st.from_attributes is None else st.from_attributes, st)
            r = find(how, d, self.paths, st)
            tag = None if r is None else whole(r[1], st)
        else:
            tag = self.function(whole(v, st))
            r = None if tag is None else tag
        if r is None:
            raise bad("union_tag_not_found", v, {"discriminator": self.text}) if self.error is None else raised(self.error, v)
        try:
            c = self.lookup.find(tag, _python)
        except ValError:
            c = None
        if c is None:
            if self.error is not None:
                raise raised(self.error, v)
            raise bad("union_tag_invalid", v, {"discriminator": self.text, "tag": str(tag), "expected_tags": self.tags})
        try:
            return c[0].validate(v, st)
        except ValError as e:
            raise e.outer(loc_item(tag))


_python = State()
