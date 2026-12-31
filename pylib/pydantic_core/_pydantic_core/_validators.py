"""SchemaValidator, and the table of the validators."""
from . import _containers as C
from . import _dataclasses as A
from . import _fields as F
from . import _functions as U
from . import _models as D
from . import _simple as M
from . import _strings as T
from . import _url as L
from . import _wrappers as W
from ._base import Some
from ._build import Definitions, check_extra, need
from ._errors import Omit, SchemaError, UseDefault, ValError, bad, not_a, omit_error, use_default_error, validation_error
from ._input import State, string_value
from ._json import JsonError, Parser, partial_mode


def _alone(cls):
    one = cls()
    return lambda schema, config, defs, build: one


def _leaf(make):
    return lambda schema, config, defs, build: make(schema, config, defs)


def _strict(cls):
    return lambda schema, config, defs, build: cls(schema, config)


TABLE = {
    "none": _alone(M.NoneValidator), "any": _alone(M.AnyValidator), "ellipsis": _alone(M.EllipsisValidator), "callable": _alone(M.CallableValidator),
    "bool": _strict(M.BoolValidator), "complex": _strict(M.ComplexValidator), "int": _leaf(M.make_int), "float": _leaf(M.make_float),
    "bytes": _leaf(M.BytesValidator), "fraction": _leaf(M.FractionValidator), "date": _leaf(M.DateValidator), "time": _leaf(M.TimeValidator),
    "datetime": _leaf(M.DateTimeValidator), "timedelta": _leaf(M.TimeDeltaValidator), "is-instance": _leaf(M.IsInstanceValidator),
    "is-subclass": _leaf(M.IsSubclassValidator), "str": _leaf(T.make_str), "decimal": _leaf(T.DecimalValidator), "literal": _leaf(T.LiteralValidator),
    "enum": _leaf(T.EnumValidator), "uuid": _leaf(T.UuidValidator), "generator": T.GeneratorValidator, "missing-sentinel": T.MissingValidator,
    "list": C.ListValidator, "deque": C.DequeValidator, "set": C.SetValidator, "frozenset": C.FrozenSetValidator, "dict": C.DictValidator,
    "ordered-dict": C.OrderedDictValidator, "counter": C.CounterValidator, "frozendict": C.make_frozendict,
    "nullable": W.NullableValidator, "json-or-python": W.JsonOrPython, "lax-or-strict": W.LaxOrStrict, "chain": W.make_chain,
    "custom-error": W.CustomErrorValidator, "call": W.CallValidator, "json": W.JsonValidator, "default": W.WithDefault,
    "definitions": W.make_definitions, "definition-ref": W.make_ref,
    "function-before": U.BeforeValidator, "function-after": U.AfterValidator, "function-plain": U.PlainValidator, "function-wrap": U.WrapValidator,
    "typed-dict": F.TypedDictValidator, "model-fields": F.ModelFieldsValidator, "named-tuple": F.NamedTupleValidator, "tuple": F.TupleValidator,
    "url": _leaf(L.UrlValidator), "multi-host-url": _leaf(L.MultiHostUrlValidator),
    "arguments": F.ArgumentsValidator, "arguments-v3": A.ArgumentsV3Validator, "dataclass-args": A.DataclassArgsValidator, "dataclass": A.DataclassValidator, "model": D.ModelValidator, "union": D.make_union, "tagged-union": D.TaggedUnionValidator,
}


def prebuilt(kind, schema, attribute):
    """What the class of a model or dataclass has already built, None without it."""
    if kind != "model" and (kind != "dataclass" or "generic_origin" in schema):
        return None
    c = need(schema, "cls")
    if not isinstance(c, type):
        return None
    d = c.__dict__
    return d.get(attribute) if d.get("__pydantic_complete__") is True else None


def build(schema, config, defs):
    if not isinstance(schema, dict):
        raise not_a(schema, "dict")
    kind = need(schema, "type")
    if defs.prebuilt:
        p = prebuilt(kind, schema, "__pydantic_validator__")
        if p is not None and not isinstance(p, SchemaValidator):
            p = getattr(p, "__pydantic_schema_validator__", None)
        if isinstance(p, SchemaValidator) and not isinstance(p._validator, NOT_PREBUILT):
            return p._validator
    make = TABLE.get(kind)
    if make is None:
        if kind == "invalid":
            raise SchemaError("Cannot construct schema with `InvalidSchema` member.")
        raise SchemaError(f'Unknown schema type: "{kind}"')
    try:
        return make(schema, config, defs, build)
    except Exception as e:
        raise SchemaError(f'Error building "{kind}" validator:\n  {F.shown(e)}') from None


NOT_PREBUILT = (U.WrapValidator, U.AfterValidator)


def _extra(x):
    if x is None:
        return None
    try:
        return check_extra(x)
    except SchemaError as e:
        raise ValueError(str(e)) from None


class SchemaValidator:
    __slots__ = ("_validator", "_slots", "_schema", "_config", "title", "_hide", "_cause", "_cache", "__weakref__")

    def __new__(cls, schema, config=None, _use_prebuilt=True):
        self = object.__new__(cls)
        defs = Definitions(_use_prebuilt)
        v = build(schema, config, defs)
        self._slots = defs.finish()
        self._validator = v
        self._schema = schema
        self._config = config or None
        config = config or {}
        t = config.get("title")
        self.title = v.get_name() if t is None else t
        self._hide = bool(config.get("hide_input_in_errors"))
        self._cause = bool(config.get("validation_error_cause"))
        c = config.get("cache_strings")
        if c not in (None, True, False, "all", "keys", "none"):
            raise ValueError("Invalid string cache mode, should be `'all'`, `'keys'`, `'none'` or a `bool`")
        self._cache = {True: "True", None: "True", "all": "True", "keys": "'keys'"}.get(c, "False")
        return self

    def _failed(self, e, kind):
        if isinstance(e, ValError):
            return validation_error(self.title, e.lines, kind, self._hide, self._cause)
        return omit_error() if isinstance(e, Omit) else use_default_error()

    def validate_python(self, input, *, strict=None, extra=None, from_attributes=None, context=None, self_instance=None, allow_partial=False, by_alias=None,
                        by_name=None):
        st = State(0, strict, None if extra is None else _extra(extra), from_attributes, context, by_alias, by_name, 0 if allow_partial is False else partial_mode(allow_partial), None, self_instance)
        try:
            return self._validator.validate(input, st)
        except (ValError, Omit, UseDefault) as e:
            x = self._failed(e, 0)
        raise x

    def isinstance_python(self, input, *, strict=None, extra=None, from_attributes=None, context=None, self_instance=None, by_alias=None, by_name=None):
        st = State(0, strict, None if extra is None else _extra(extra), from_attributes, context, by_alias, by_name, 0, None, self_instance)
        try:
            self._validator.validate(input, st)
            return True
        except ValError:
            return False
        except (Omit, UseDefault) as e:
            x = self._failed(e, 0)
        raise x

    def validate_json(self, input, *, strict=None, extra=None, context=None, self_instance=None, allow_partial=False, by_alias=None, by_name=None):
        partial = 0 if allow_partial is False else partial_mode(allow_partial)
        st = State(1, strict, None if extra is None else _extra(extra), None, context, by_alias, by_name, partial, None, self_instance)
        try:
            b = W.json_bytes(input, _python)
            p = Parser(b, True, partial, True)
            try:
                v = p.run()
            except JsonError as e:
                raise bad("json_invalid", input, {"error": e.describe(b)}) from None
            st.repeated = p.repeated
            return self._validator.validate(v, st)
        except (ValError, Omit, UseDefault) as e:
            x = self._failed(e, 1)
        raise x

    def validate_strings(self, input, *, strict=None, extra=None, context=None, allow_partial=False, by_alias=None, by_name=None):
        partial = partial_mode(allow_partial)
        try:
            v = string_value(input)
            st = State(2, strict, _extra(extra), None, context, by_alias, by_name, partial)
            return self._validator.validate(v, st)
        except (ValError, Omit, UseDefault) as e:
            x = self._failed(e, 2)
        raise x

    def validate_assignment(self, obj, field_name, field_value, *, strict=None, extra=None, from_attributes=None, context=None, by_alias=None, by_name=None):
        if not isinstance(field_name, str):
            raise not_a(field_name, "str")
        st = State(0, strict, None if extra is None else _extra(extra), from_attributes, context, by_alias, by_name, 0, field_name)
        try:
            return self._validator.validate_assignment(obj, field_name, field_value, st)
        except (ValError, Omit, UseDefault) as e:
            x = self._failed(e, 0)
        raise x

    def get_default_value(self, *, strict=None, context=None):
        st = State(0, strict, None, None, context)
        try:
            r = self._validator.default_value(None, st)
        except (ValError, Omit, UseDefault) as e:
            x = self._failed(e, 0)
        else:
            return None if r is None else Some(r[0])
        raise x

    def __reduce__(self):
        return type(self), (self._schema, self._config, False)

    def __repr__(self):
        t = '"' + str(self.title).replace("\\", "\\\\").replace('"', '\\"') + '"'
        return f"SchemaValidator(title={t}, validator={self._validator.get_name()}, definitions={[s.get_name() for s in self._slots.values()]}, cache_strings={self._cache})"


_python = State()
SchemaValidator.__module__ = "pydantic_core._pydantic_core"
