"""The validators around other validators."""
from copy import deepcopy

from ._base import PydanticUndefined
from ._build import RECURSION_LIMIT, is_strict, need, option
from ._errors import TYPES, Omit, PydanticCustomError, PydanticKnownError, SchemaError, UseDefault, ValError, bad, Line
from ._input import LAX, State, as_python, v_bytes
from ._json import JsonError, Parser, parse
from ._simple import AnyValidator, Validator


class NullableValidator(Validator):
    __slots__ = ("inner", "name", "plain")

    def __init__(self, schema, config, defs, build):
        self.inner = build(need(schema, "schema"), config, defs)
        self.name = f"nullable[{self.inner.get_name()}]"
        self.plain = self.inner.plain | 1

    def get_name(self):
        return self.name

    def validate(self, v, st):
        return None if v is None else self.inner.validate(v, st)


class JsonOrPython(Validator):
    __slots__ = ("json", "python", "name")

    def __init__(self, schema, config, defs, build):
        j, p = need(schema, "json_schema"), need(schema, "python_schema")
        self.json = build(j, config, defs)
        self.python = build(p, config, defs)
        self.name = f"json-or-python[json={self.json.get_name()},python={self.python.get_name()}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        return (self.json if st.input_type else self.python).validate(v, st)


class LaxOrStrict(Validator):
    __slots__ = ("strict", "lax", "exact", "name")

    def __init__(self, schema, config, defs, build):
        self.lax = build(need(schema, "lax_schema"), config, defs)
        self.exact = build(need(schema, "strict_schema"), config, defs)
        self.strict = is_strict(schema, config)
        self.name = f"lax-or-strict[lax={self.lax.get_name()},strict={self.exact.get_name()}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        if self.strict if st.strict is None else st.strict:
            return self.exact.validate(v, st)
        if st.exact >= 0:
            try:
                return self.exact.validate(v, st)
            except Exception:
                st.floor(LAX)
        return self.lax.validate(v, st)


class ChainValidator(Validator):
    __slots__ = ("steps", "name")

    def __init__(self, steps):
        self.steps = steps
        self.name = f"chain[{','.join(s.get_name() for s in steps)}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        first = True
        for s in self.steps:
            if first:
                v = s.validate(v, st)
                first = False
            else:
                v = as_python(s, v, st)
        return v


def make_chain(schema, config, defs, build):
    steps = []
    for s in need(schema, "steps"):
        x = build(s, config, defs)
        if type(x) is ChainValidator:
            steps.extend(x.steps)
        else:
            steps.append(x)
    if not steps:
        raise SchemaError("One or more steps are required for a chain validator")
    return steps[0] if len(steps) == 1 else ChainValidator(steps)


def custom_error(schema):
    """The error that the schema wants in place of any other, None without one."""
    name = schema.get("custom_error_type")
    if name is None:
        return None
    context = schema.get("custom_error_context")
    if name in TYPES:
        if "custom_error_message" in schema:
            raise SchemaError("custom_error_message should not be provided if 'custom_error_type' matches a known error")
        return PydanticKnownError(name, context)
    return PydanticCustomError(name, need(schema, "custom_error_message"), context)


class CustomErrorValidator(Validator):
    __slots__ = ("inner", "error", "name")

    def __init__(self, schema, config, defs, build):
        self.error = custom_error(schema)
        self.inner = build(need(schema, "schema"), config, defs)
        self.name = f"custom-error[{self.inner.get_name()}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        try:
            return self.inner.validate(v, st)
        except Exception:
            from ._functions import raised
            raise raised(self.error, v) from None


class CallValidator(Validator):
    __slots__ = ("function", "args", "result", "name")

    def __init__(self, schema, config, defs, build):
        self.args = build(need(schema, "arguments_schema"), config, defs)
        r = schema.get("return_schema")
        self.result = None if r is None else build(r, config, defs)
        f = self.function = need(schema, "function")
        n = schema.get("function_name")
        if n is None:
            n = getattr(f, "__name__", None)
            if n is None:
                n = f.func.__name__ if hasattr(f, "func") else "<unknown>"
        self.name = f"call[{n}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        a = self.args.validate(v, st)
        if type(a) is tuple and len(a) == 2 and isinstance(a[0], tuple) and isinstance(a[1], dict):
            r = self.function(*a[0], **a[1])
        elif isinstance(a, dict):
            r = self.function(**a)
        else:
            raise TypeError("Arguments validator should return a tuple of (args, kwargs) or a dict of kwargs")
        if self.result is None:
            return r
        try:
            return as_python(self.result, r, st)
        except ValError as e:
            raise e.outer("return")


def json_bytes(v, st):
    """The bytes of a JSON text."""
    try:
        return v_bytes(v, False, st)
    except ValError as e:
        for x in e.lines:
            if x.type.name == "bytes_type":
                raise bad("json_type", v) from None
        raise


class JsonValidator(Validator):
    __slots__ = ("inner", "name")

    def __init__(self, schema, config, defs, build):
        s = schema.get("schema")
        x = None if s is None else build(s, config, defs)
        self.inner = None if type(x) is AnyValidator else x
        self.name = f"json[{'any' if self.inner is None else self.inner.get_name()}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        b = json_bytes(v, st)
        p = Parser(b, True, st.partial, self.inner is not None)
        try:
            x = p.run()
        except JsonError as e:
            raise bad("json_invalid", v, {"error": e.describe(b)}) from None
        if self.inner is None:
            return x
        old = st.kind, st.input_type, st.repeated
        st.kind = st.input_type = 1
        st.repeated = p.repeated
        try:
            return self.inner.validate(x, st)
        finally:
            st.kind, st.input_type, st.repeated = old


class WithDefault(Validator):
    __slots__ = ("default", "factory", "takes_data", "on_error", "inner", "check", "copy", "name", "plain")

    def __init__(self, schema, config, defs, build):
        f = self.factory = schema.get("default_factory")
        d = self.default = schema.get("default", PydanticUndefined) if "default" in schema else _nothing
        if f is not None and d is not _nothing:
            raise SchemaError("'default' and 'default_factory' cannot be used together")
        self.takes_data = bool(schema.get("default_factory_takes_data"))
        self.on_error = schema.get("on_error") or "raise"
        if self.on_error == "default" and not self.has_default():
            raise SchemaError("'on_error = default' requires a `default` or `default_factory`")
        self.inner = build(need(schema, "schema"), config, defs)
        self.copy = False
        if d is not _nothing:
            try:
                hash(d)
            except Exception:
                self.copy = True
        self.check = bool(option(schema, config, "validate_default"))
        self.name = f"default[{self.inner.get_name()}]"
        self.plain = self.inner.plain

    def fixed(self):
        """Whether the default is always this object."""
        return self.default is not _nothing and not self.copy and not self.check

    def has_default(self):
        return self.factory is not None or self.default is not _nothing

    def get_name(self):
        return self.name

    def validate(self, v, st):
        if v is PydanticUndefined and st.kind == 0:
            return self.default_value(None, st)[0]
        try:
            return self.inner.validate(v, st)
        except UseDefault:
            r = self.default_value(None, st)
            if r is None:
                raise
            return r[0]
        except Exception:
            if self.on_error == "raise":
                raise
            if self.on_error == "omit":
                raise Omit from None
        return self.default_value(None, st)[0]

    def default_value(self, loc, st):
        f = self.factory
        if f is not None:
            if self.takes_data:
                if st.has_field_error:
                    e = bad("default_factory_not_called", PydanticUndefined)
                    raise e if loc is None else e.outer(loc)
                r = f({} if st.data is None else st.data)
            else:
                r = f()
        elif self.default is _nothing:
            return None
        else:
            r = self.default
            if self.copy:
                r = type(r)() if type(r) in (list, dict, set) and not r else deepcopy(r)
        if self.check:
            try:
                r = as_python(self.inner, r, st)
            except UseDefault:
                raise
            except Exception as e:
                if self.on_error == "omit":
                    raise Omit from None
                if loc is not None and isinstance(e, ValError):
                    e.outer(loc)
                raise
        return (r,)


_nothing = object()


class DefinitionRef(Validator):
    __slots__ = ("slot",)

    def __init__(self, slot):
        self.slot = slot

    def get_name(self):
        return self.slot.get_name()

    def enter(self, v, st):
        key = (id(v), id(self.slot))
        if st.guard is None:
            st.guard = set()
        elif key in st.guard:
            raise bad("recursion_loop", v)
        if st.depth >= RECURSION_LIMIT:
            raise bad("recursion_depth_exceeded", v)
        st.guard.add(key)
        st.depth += 1
        return key

    def validate(self, v, st):
        st.partial = 0
        if st.kind and not (st.kind == 2 and isinstance(v, dict)):
            return self.slot.value.validate(v, st)
        key = self.enter(v, st)
        try:
            return self.slot.value.validate(v, st)
        finally:
            st.depth -= 1
            st.guard.discard(key)

    def default_value(self, loc, st):
        return self.slot.value.default_value(loc, st)

    def validate_assignment(self, obj, name, value, st):
        key = self.enter(obj, st)
        try:
            return self.slot.value.validate_assignment(obj, name, value, st)
        finally:
            st.depth -= 1
            st.guard.discard(key)


def make_definitions(schema, config, defs, build):
    for s in need(schema, "definitions"):
        ref = need(s, "ref")
        defs.add(ref, build(s, config, defs))
    return build(need(schema, "schema"), config, defs)


def make_ref(schema, config, defs, build):
    return DefinitionRef(defs.get(need(schema, "schema_ref")))
