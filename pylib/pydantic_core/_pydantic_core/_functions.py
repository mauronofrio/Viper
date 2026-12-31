"""The validators that call the user's functions."""
from ._build import need
from ._errors import Line, Omit, PydanticCustomError, PydanticKnownError, PydanticOmit, PydanticUseDefault, UseDefault, ValError, ValidationError, bad, loc_item, safe_repr
from ._input import as_python
from ._lookup import whole
from ._simple import Validator
from ._strings import InternalValidator


def raised(e, v):
    """The ValError of a PydanticCustomError or PydanticKnownError."""
    return ValError([Line(e._as_type() if isinstance(e, PydanticCustomError) else e._known, v)])


def converted(e, v):
    """What an exception of the user's code means for the validation of v."""
    if isinstance(e, ValueError):
        if isinstance(e, (PydanticCustomError, PydanticKnownError)):
            return raised(e, v)
        if isinstance(e, ValidationError):
            return ValError([Line(x.type, x.input, None if x.loc is None else list(x.loc)) for x in e._lines])
        name = "value_error"
    elif isinstance(e, AssertionError):
        name = "assertion_error"
    elif isinstance(e, PydanticOmit):
        return Omit()
    elif isinstance(e, PydanticUseDefault):
        return UseDefault()
    else:
        return e
    try:
        str(e).encode()
    except Exception as x:
        return x
    return bad(name, v, {"error": e})


def function_name(f):
    try:
        return f.__name__
    except AttributeError:
        return repr(f)


class ValidationInfo:
    __slots__ = ("config", "context", "data", "field_name", "mode")

    def __init__(self, st, config, field_name):
        self.config = config
        self.context = st.context
        self.data = st.data
        self.field_name = field_name
        self.mode = MODES[st.input_type]

    def __repr__(self):
        c, d, f = (safe_repr(x) for x in (self.context, self.data, self.field_name))
        return f"ValidationInfo(config={self.config!r}, context={c}, data={d}, field_name={f})"


MODES = ("python", "json", "string")
ValidationInfo.__module__ = "pydantic_core._pydantic_core"


class _Function(Validator):
    __slots__ = ("inner", "function", "config", "name", "field", "info")

    def __init__(self, schema, config, defs, build):
        self.inner = build(need(schema, "schema"), config, defs) if self.kind != "function-plain" else None
        d = need(schema, "function")
        self.function = need(d, "function")
        self.info = need(d, "type") == "with-info"
        self.field = d.get("field_name")
        self.config = config
        n = f"{self.kind}[{function_name(self.function)}()"
        self.name = n + (f", {self.inner.get_name()}]" if self.kind in ("function-before", "function-after") else "]")

    def get_name(self):
        return self.name

    def about(self, st):
        return ValidationInfo(st, self.config, self.field if st.field_name is None else st.field_name)

    def call(self, x, v, st):
        """The function on x; v: the input that errors are about."""
        try:
            return self.function(x, self.about(st)) if self.info else self.function(x)
        except Exception as e:
            r = converted(e, v)
            if r is e:
                raise
        raise r


class BeforeValidator(_Function):
    __slots__ = ()
    kind = "function-before"

    def validate(self, v, st):
        return as_python(self.inner, self.call(whole(v, st), v, st), st)

    def validate_assignment(self, obj, name, value, st):
        return self.inner.validate_assignment(self.call(obj, obj, st), name, value, st)


class AfterValidator(_Function):
    __slots__ = ()
    kind = "function-after"

    def validate(self, v, st):
        return self.call(self.inner.validate(v, st), v, st)

    def validate_assignment(self, obj, name, value, st):
        return self.call(self.inner.validate_assignment(obj, name, value, st), obj, st)


class PlainValidator(_Function):
    __slots__ = ()
    kind = "function-plain"

    def validate(self, v, st):
        return self.call(whole(v, st), v, st)


class ValidatorCallable:
    __slots__ = ("_v",)

    def __init__(self, v):
        self._v = v

    def __call__(self, input_value, outer_location=None):
        return self._v.validate(input_value, None if outer_location is None else loc_item(outer_location))

    def __repr__(self):
        return f"ValidatorCallable({self._v.validator.get_name()})"


class AssignmentValidatorCallable:
    __slots__ = ("_v", "_name", "_value")

    def __init__(self, v, name, value):
        self._v = v
        self._name = name
        self._value = value

    def __call__(self, input_value, outer_location=None):
        return self._v.validate_assignment(input_value, self._name, self._value, None if outer_location is None else loc_item(outer_location))

    def __repr__(self):
        return f"AssignmentValidatorCallable({self._v.validator.get_name()})"


ValidatorCallable.__module__ = AssignmentValidatorCallable.__module__ = "pydantic_core._pydantic_core"


class WrapValidator(_Function):
    __slots__ = ("hide", "cause")
    kind = "function-wrap"

    def __init__(self, schema, config, defs, build):
        _Function.__init__(self, schema, config, defs, build)
        config = config or {}
        self.hide = bool(config.get("hide_input_in_errors"))
        self.cause = bool(config.get("validation_error_cause"))

    def wrap(self, handler, x, v, st):
        try:
            return self.function(x, handler, self.about(st)) if self.info else self.function(x, handler)
        except Exception as e:
            r = converted(e, v)
            if r is e:
                raise
        raise r

    def validate(self, v, st):
        i = InternalValidator("ValidatorCallable", self.inner, st, self.hide, self.cause)
        try:
            return self.wrap(ValidatorCallable(i), whole(v, st), v, st)
        finally:
            st.exact = i.st.exact
            st.fields_set_count = i.st.fields_set_count

    def validate_assignment(self, obj, name, value, st):
        i = InternalValidator("AssignmentValidatorCallable", self.inner, st, self.hide, self.cause)
        return self.wrap(AssignmentValidatorCallable(i, name, value), obj, obj, st)
