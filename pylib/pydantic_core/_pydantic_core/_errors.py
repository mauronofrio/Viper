"""What pydantic_core says when a value is not valid: the types of errors, lines with their place, and the exceptions."""
import os
import warnings

UNDEFINED_REPR = "PydanticUndefined"


def rust_float(x):
    """A float as Rust writes it: no exponent, no .0"""
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "inf" if x > 0 else "-inf"
    s = repr(x)
    if "e" in s:
        s = format(_decimal(s), "f")
    return s[:-2] if s.endswith(".0") else s


def _decimal(s):
    from decimal import Decimal
    return Decimal(s)


def is_i64(x):
    return -0x8000000000000000 <= x <= 0x7fffffffffffffff


def safe_repr(v):
    try:
        return repr(v)
    except Exception:
        try:
            return f"<unprintable {type(v).__qualname__} object>"
        except Exception:
            return "<unprintable object>"


def truncated(s, most=50):
    """The text, or its two ends when it takes more than `most` bytes."""
    if len(s) * 4 <= most:
        return s
    b = s.encode("utf-8", "replace")
    if len(b) <= most:
        return s
    mid = (most + 1) // 2
    lo = mid
    while b[lo] & 0xC0 == 0x80:
        lo -= 1
    hi = len(b) - (mid - 1)
    while hi < len(b) and b[hi] & 0xC0 == 0x80:
        hi += 1
    return b[:lo].decode() + "..." + b[hi:].decode()


# type: (name in messages, template, template for JSON or None, ((field, kind), ...)); kinds: S text, N number, U length, I integer, O length or None, A anything
TYPES = {
    'no_such_attribute': ('NoSuchAttribute', "Object has no attribute '{attribute}'", None, (('attribute', 'S'),)),
    'json_invalid': ('JsonInvalid', 'Invalid JSON: {error}', None, (('error', 'S'),)),
    'json_type': ('JsonType', 'JSON input should be string, bytes or bytearray', None, ()),
    'needs_python_object': ('NeedsPythonObject', 'Cannot check `{method_name}` when validating from json, use a JsonOrPython validator instead', None, (('method_name', 'S'),)),
    'recursion_loop': ('RecursionLoop', 'Recursion error - cyclic reference detected', None, ()),
    'recursion_depth_exceeded': ('RecursionDepthExceeded', 'Recursion error - maximum validation depth exceeded', None, ()),
    'missing': ('Missing', 'Field required', None, ()),
    'frozen_field': ('FrozenField', 'Field is frozen', None, ()),
    'frozen_instance': ('FrozenInstance', 'Instance is frozen', None, ()),
    'extra_forbidden': ('ExtraForbidden', 'Extra inputs are not permitted', None, ()),
    'invalid_key': ('InvalidKey', 'Keys should be strings', None, ()),
    'get_attribute_error': ('GetAttributeError', 'Error extracting attribute: {error}', None, (('error', 'S'),)),
    'model_type': ('ModelType', 'Input should be a valid dictionary or instance of {class_name}', 'Input should be an object', (('class_name', 'S'),)),
    'model_attributes_type': ('ModelAttributesType', 'Input should be a valid dictionary or object to extract fields from', 'Input should be an object', ()),
    'dataclass_type': ('DataclassType', 'Input should be a dictionary or an instance of {class_name}', 'Input should be an object', (('class_name', 'S'),)),
    'dataclass_exact_type': ('DataclassExactType', 'Input should be an instance of {class_name}', None, (('class_name', 'S'),)),
    'named_tuple_type': ('NamedTupleType', 'Input should be a tuple, list, dictionary or an instance of {class_name}', 'Input should be an array or an object', (('class_name', 'S'),)),
    'default_factory_not_called': ('DefaultFactoryNotCalled', 'The default factory uses validated data, but at least one validation error occurred', None, ()),
    'none_required': ('NoneRequired', 'Input should be None', 'Input should be null', ()),
    'greater_than': ('GreaterThan', 'Input should be greater than {gt}', None, (('gt', 'N'),)),
    'greater_than_equal': ('GreaterThanEqual', 'Input should be greater than or equal to {ge}', None, (('ge', 'N'),)),
    'less_than': ('LessThan', 'Input should be less than {lt}', None, (('lt', 'N'),)),
    'less_than_equal': ('LessThanEqual', 'Input should be less than or equal to {le}', None, (('le', 'N'),)),
    'multiple_of': ('MultipleOf', 'Input should be a multiple of {multiple_of}', None, (('multiple_of', 'N'),)),
    'finite_number': ('FiniteNumber', 'Input should be a finite number', None, ()),
    'too_short': ('TooShort', '{field_type} should have at least {min_length} item{expected_plural} after validation, not {actual_length}', None, (('field_type', 'S'), ('min_length', 'U'), ('actual_length', 'U'))),
    'too_long': ('TooLong', '{field_type} should have at most {max_length} item{expected_plural} after validation, not {actual_length}', None, (('field_type', 'S'), ('max_length', 'U'), ('actual_length', 'O'))),
    'iterable_type': ('IterableType', 'Input should be iterable', 'Input should be a valid array', ()),
    'iteration_error': ('IterationError', 'Error iterating over object, error: {error}', None, (('error', 'S'),)),
    'string_type': ('StringType', 'Input should be a valid string', None, ()),
    'string_unicode': ('StringUnicode', 'Input should be a valid string, unable to parse raw data as a unicode string', None, ()),
    'string_too_short': ('StringTooShort', 'String should have at least {min_length} character{expected_plural}', None, (('min_length', 'U'),)),
    'string_too_long': ('StringTooLong', 'String should have at most {max_length} character{expected_plural}', None, (('max_length', 'U'),)),
    'string_pattern_mismatch': ('StringPatternMismatch', "String should match pattern '{pattern}'", None, (('pattern', 'S'),)),
    'string_not_ascii': ('StringNotAscii', 'String should contain only ASCII characters', None, ()),
    'enum': ('Enum', 'Input should be {expected}', None, (('expected', 'S'),)),
    'dict_type': ('DictType', 'Input should be a valid dictionary', 'Input should be an object', ()),
    'frozen_dict_type': ('FrozenDictType', 'Input should be a valid frozendict', 'Input should be an object', ()),
    'ordered_dict_type': ('OrderedDictType', 'Input should be a valid OrderedDict', 'Input should be an object', ()),
    'counter_type': ('CounterType', 'Input should be a valid Counter', 'Input should be an object', ()),
    'mapping_type': ('MappingType', 'Input should be a valid mapping, error: {error}', None, (('error', 'S'),)),
    'list_type': ('ListType', 'Input should be a valid list', 'Input should be a valid array', ()),
    'deque_type': ('DequeType', 'Input should be a valid deque', 'Input should be a valid array', ()),
    'tuple_type': ('TupleType', 'Input should be a valid tuple', 'Input should be a valid array', ()),
    'set_type': ('SetType', 'Input should be a valid set', 'Input should be a valid array', ()),
    'set_item_not_hashable': ('SetItemNotHashable', 'Set items should be hashable', None, ()),
    'bool_type': ('BoolType', 'Input should be a valid boolean', None, ()),
    'bool_parsing': ('BoolParsing', 'Input should be a valid boolean, unable to interpret input', None, ()),
    'int_type': ('IntType', 'Input should be a valid integer', None, ()),
    'int_parsing': ('IntParsing', 'Input should be a valid integer, unable to parse string as an integer', None, ()),
    'int_parsing_size': ('IntParsingSize', 'Unable to parse input string as an integer, exceeded maximum size', None, ()),
    'int_from_float': ('IntFromFloat', 'Input should be a valid integer, got a number with a fractional part', None, ()),
    'float_type': ('FloatType', 'Input should be a valid number', None, ()),
    'float_parsing': ('FloatParsing', 'Input should be a valid number, unable to parse string as a number', None, ()),
    'bytes_type': ('BytesType', 'Input should be a valid bytes', None, ()),
    'bytes_too_short': ('BytesTooShort', 'Data should have at least {min_length} byte{expected_plural}', None, (('min_length', 'U'),)),
    'bytes_too_long': ('BytesTooLong', 'Data should have at most {max_length} byte{expected_plural}', None, (('max_length', 'U'),)),
    'bytes_invalid_encoding': ('BytesInvalidEncoding', 'Data should be valid {encoding}: {encoding_error}', None, (('encoding', 'S'), ('encoding_error', 'S'))),
    'value_error': ('ValueError', 'Value error, {error}', None, (('error', 'A'),)),
    'assertion_error': ('AssertionError', 'Assertion failed, {error}', None, (('error', 'A'),)),
    'literal_error': ('LiteralError', 'Input should be {expected}', None, (('expected', 'S'),)),
    'missing_sentinel_error': ('MissingSentinelError', "Input should be the 'MISSING' sentinel", None, ()),
    'ellipsis_error': ('EllipsisError', "Input should be the 'Ellipsis' literal", None, ()),
    'date_type': ('DateType', 'Input should be a valid date', None, ()),
    'date_parsing': ('DateParsing', 'Input should be a valid date in the format YYYY-MM-DD, {error}', None, (('error', 'S'),)),
    'date_from_datetime_parsing': ('DateFromDatetimeParsing', 'Input should be a valid date or datetime, {error}', None, (('error', 'S'),)),
    'date_from_datetime_inexact': ('DateFromDatetimeInexact', 'Datetimes provided to dates should have zero time - e.g. be exact dates', None, ()),
    'date_past': ('DatePast', 'Date should be in the past', None, ()),
    'date_future': ('DateFuture', 'Date should be in the future', None, ()),
    'time_type': ('TimeType', 'Input should be a valid time', None, ()),
    'time_parsing': ('TimeParsing', 'Input should be in a valid time format, {error}', None, (('error', 'S'),)),
    'datetime_type': ('DatetimeType', 'Input should be a valid datetime', None, ()),
    'datetime_parsing': ('DatetimeParsing', 'Input should be a valid datetime, {error}', None, (('error', 'S'),)),
    'datetime_object_invalid': ('DatetimeObjectInvalid', 'Invalid datetime object, got {error}', None, (('error', 'S'),)),
    'datetime_from_date_parsing': ('DatetimeFromDateParsing', 'Input should be a valid datetime or date, {error}', None, (('error', 'S'),)),
    'datetime_past': ('DatetimePast', 'Input should be in the past', None, ()),
    'datetime_future': ('DatetimeFuture', 'Input should be in the future', None, ()),
    'timezone_naive': ('TimezoneNaive', 'Input should not have timezone info', None, ()),
    'timezone_aware': ('TimezoneAware', 'Input should have timezone info', None, ()),
    'timezone_offset': ('TimezoneOffset', 'Timezone offset of {tz_expected} required, got {tz_actual}', None, (('tz_expected', 'I'), ('tz_actual', 'I'))),
    'time_delta_type': ('TimeDeltaType', 'Input should be a valid timedelta', 'Input should be a valid duration', ()),
    'time_delta_parsing': ('TimeDeltaParsing', 'Input should be a valid timedelta, {error}', 'Input should be a valid duration, {error}', (('error', 'S'),)),
    'frozen_set_type': ('FrozenSetType', 'Input should be a valid frozenset', 'Input should be a valid array', ()),
    'is_instance_of': ('IsInstanceOf', 'Input should be an instance of {class}', None, (('class', 'S'),)),
    'is_subclass_of': ('IsSubclassOf', 'Input should be a subclass of {class}', None, (('class', 'S'),)),
    'callable_type': ('CallableType', 'Input should be callable', None, ()),
    'union_tag_invalid': ('UnionTagInvalid', "Input tag '{tag}' found using {discriminator} does not match any of the expected tags: {expected_tags}", None, (('discriminator', 'S'), ('tag', 'S'), ('expected_tags', 'S'))),
    'union_tag_not_found': ('UnionTagNotFound', 'Unable to extract tag using discriminator {discriminator}', None, (('discriminator', 'S'),)),
    'arguments_type': ('ArgumentsType', 'Arguments must be a tuple, list or a dictionary', 'Arguments must be an array or an object', ()),
    'missing_argument': ('MissingArgument', 'Missing required argument', None, ()),
    'unexpected_keyword_argument': ('UnexpectedKeywordArgument', 'Unexpected keyword argument', None, ()),
    'missing_keyword_only_argument': ('MissingKeywordOnlyArgument', 'Missing required keyword only argument', None, ()),
    'unexpected_positional_argument': ('UnexpectedPositionalArgument', 'Unexpected positional argument', None, ()),
    'missing_positional_only_argument': ('MissingPositionalOnlyArgument', 'Missing required positional only argument', None, ()),
    'multiple_argument_values': ('MultipleArgumentValues', 'Got multiple values for argument', None, ()),
    'url_type': ('UrlType', 'URL input should be a string or URL', None, ()),
    'url_parsing': ('UrlParsing', 'Input should be a valid URL, {error}', None, (('error', 'S'),)),
    'url_syntax_violation': ('UrlSyntaxViolation', 'Input violated strict URL syntax rules, {error}', None, (('error', 'S'),)),
    'url_too_long': ('UrlTooLong', 'URL should have at most {max_length} character{expected_plural}', None, (('max_length', 'U'),)),
    'url_scheme': ('UrlScheme', 'URL scheme should be {expected_schemes}', None, (('expected_schemes', 'S'),)),
    'uuid_type': ('UuidType', 'UUID input should be a string, bytes or UUID object', None, ()),
    'uuid_parsing': ('UuidParsing', 'Input should be a valid UUID, {error}', None, (('error', 'S'),)),
    'uuid_version': ('UuidVersion', 'UUID version {expected_version} expected', None, (('expected_version', 'U'),)),
    'decimal_type': ('DecimalType', 'Decimal input should be an integer, float, string or Decimal object', None, ()),
    'decimal_parsing': ('DecimalParsing', 'Input should be a valid decimal', None, ()),
    'decimal_max_digits': ('DecimalMaxDigits', 'Decimal input should have no more than {max_digits} digit{expected_plural} in total', None, (('max_digits', 'U'),)),
    'decimal_max_places': ('DecimalMaxPlaces', 'Decimal input should have no more than {decimal_places} decimal place{expected_plural}', None, (('decimal_places', 'U'),)),
    'decimal_whole_digits': ('DecimalWholeDigits', 'Decimal input should have no more than {whole_digits} digit{expected_plural} before the decimal point', None, (('whole_digits', 'U'),)),
    'fraction_type': ('FractionType', 'Fraction input should be an integer, float, string or Fraction object', None, ()),
    'fraction_parsing': ('FractionParsing', 'Input is not a valid fraction', None, ()),
    'complex_type': ('ComplexType', 'Input should be a valid python complex object, a number, or a valid complex string following the rules at https://docs.python.org/3/library/functions.html#complex', None, ()),
    'complex_str_parsing': ('ComplexStrParsing', 'Input should be a valid complex string following the rules at https://docs.python.org/3/library/functions.html#complex', None, ()),
}


KIND_NAMES = {"S": "String", "N": "Number", "U": "usize", "I": "i32", "O": "Option<usize>", "A": "Option<Py<PyAny>>"}
DEFAULTS = {"S": "", "N": 0, "U": 0, "I": 0, "O": None, "A": None}
PLURAL = {"too_short": "min_length", "too_long": "max_length", "string_too_short": "min_length", "string_too_long": "max_length", "bytes_too_short": "min_length", "bytes_too_long": "max_length",
          "url_too_long": "max_length", "decimal_max_digits": "max_digits", "decimal_max_places": "decimal_places", "decimal_whole_digits": "whole_digits"}


def _index(v):
    try:
        return v.__index__()
    except AttributeError:
        raise TypeError from None


def _extract(kind, v):
    """The value of a context as the field wants it, or TypeError."""
    if kind == "S":
        if not isinstance(v, str):
            raise TypeError
        return v
    if kind == "A":
        return v
    if kind == "O" and v is None:
        return None
    if kind == "N":
        try:
            n = _index(v)
            if is_i64(n):
                return n
        except TypeError:
            pass
        if isinstance(v, str):
            return v
        try:
            return v.__float__()
        except AttributeError:
            raise TypeError from None
    n = _index(v)
    if not (-0x80000000 <= n <= 0x7fffffff if kind == "I" else 0 <= n <= 0xffffffffffffffff):
        raise TypeError
    return n


class ErrorType:
    """The type of an error with the values its message needs; context: what the user gave."""
    __slots__ = ("name", "values", "context")

    def __init__(self, name, values=None, context=None):
        self.name = name
        self.values = values
        self.context = context

    def render(self, json=False):
        row = TYPES[self.name]
        text = row[2] if json and row[2] is not None else row[1]
        values = self.values
        if not values:
            return text
        for k, v in values.items():
            if isinstance(v, float) and k != "error":
                v = rust_float(v)
            elif v is None:
                v = "more" if k == "actual_length" else "None"
            elif not isinstance(v, str):
                v = str(v)
            text = text.replace("{" + k + "}", v)
        n = PLURAL.get(self.name)
        if n is not None:
            text = text.replace("{expected_plural}", "" if values[n] == 1 else "s")
        return text

    def as_context(self):
        if self.values:
            d = dict(self.values)
            if self.context is not None:
                d.update(self.context)
            return d
        return None if self.context is None else dict(self.context)

    def template(self):
        return TYPES[self.name][1]


class CustomType(ErrorType):
    __slots__ = ("message_template",)

    def __init__(self, name, message_template, context):
        self.name = name
        self.values = None
        self.context = context
        self.message_template = message_template

    def render(self, json=False):
        return format_message(self.message_template, self.context)

    def as_context(self):
        return None if self.context is None else dict(self.context)


def error_type(name, context):
    """The type of that name with the context a user gave."""
    row = TYPES.get(name)
    if row is None:
        raise KeyError(f"Invalid error type: '{name}'")
    values = None
    if row[3]:
        values = {}
        for field, kind in row[3]:
            if context is None or field not in context:
                raise TypeError(f"{row[0]}: '{field}' required in context")
            try:
                values[field] = _extract(kind, context[field])
            except TypeError:
                raise TypeError(f"{row[0]}: '{field}' context value must be a {'u64' if name.startswith('decimal_') else KIND_NAMES[kind]}") from None
    return ErrorType(name, values, context)


def format_message(template, context):
    if context is not None:
        for k, v in context.items():
            if not isinstance(k, str):
                raise not_a(k, "str")
            template = template.replace("{" + k + "}", v if isinstance(v, str) else str(v))
    return template


def list_all_errors():
    out = []
    for name, (_, text, json, fields) in TYPES.items():
        e = ErrorType(name, {f: DEFAULTS[k] for f, k in fields})
        d = {"type": name, "message_template_python": text, "example_message_python": e.render()}
        if json is not None and json != text:
            d["message_template_json"] = json
            d["example_message_json"] = e.render(True)
        d["example_context"] = e.as_context()
        out.append(d)
    return out


# ---------------------------------------------------------------- lines and what validators raise

class Line:
    """One error; loc is reversed: the outermost place is the last."""
    __slots__ = ("type", "input", "loc")

    def __init__(self, type, input, loc=None):
        self.type = type
        self.input = input
        self.loc = loc

    def outer(self, item):
        if self.loc is None:
            self.loc = [item]
        else:
            self.loc.append(item)
        return self

    def copy(self):
        return Line(self.type, self.input, None if self.loc is None else list(self.loc))


class ValError(Exception):
    """The value is not valid."""

    def __init__(self, lines):
        self.lines = lines

    def outer(self, item):
        for e in self.lines:
            if e.loc is None:
                e.loc = [item]
            else:
                e.loc.append(item)
        return self


class Omit(Exception):
    pass


class UseDefault(Exception):
    pass


def bad(name, input, values=None):
    return ValError([Line(ErrorType(name, values), input)])


def loc_item(v):
    if isinstance(v, str):
        return v if type(v) is str else str.__str__(v)
    try:
        n = _index(v)
        if is_i64(n):
            return n
    except Exception:
        pass
    return safe_repr(v)


def loc_text(loc):
    return ".".join([f"`{x}`" if isinstance(x, str) and "." in x else str(x) for x in reversed(loc)])


# ---------------------------------------------------------------- exceptions

_url_env = None
_url_prefix = None


def include_url_env():
    global _url_env
    if _url_env is None:
        old = os.environ.get("PYDANTIC_ERRORS_OMIT_URL")
        if old is not None:
            try:
                warnings.warn("PYDANTIC_ERRORS_OMIT_URL is deprecated, use PYDANTIC_ERRORS_INCLUDE_URL instead", DeprecationWarning, 1)
            except Exception:
                pass
            _url_env = not old
        else:
            v = os.environ.get("PYDANTIC_ERRORS_INCLUDE_URL")
            _url_env = v is None or v == "1" or v.lower() == "true"
    return _url_env


def url_prefix(wanted):
    global _url_prefix
    if not wanted:
        return None
    if _url_prefix is None:
        try:
            from pydantic import __version__ as v
            v = ".".join(v.split(".")[:2])
        except Exception:
            v = "latest"
        _url_prefix = f"https://errors.pydantic.dev/{v}/v/"
    return _url_prefix


def input_type_of(name):
    if name not in ("python", "json", "string"):
        raise ValueError(f"Invalid error mode: {name}")
    return name


def line_of(d):
    """A line from the dictionary a user gave."""
    if not isinstance(d, dict):
        raise not_a(d, "dict")
    if "type" not in d:
        raise KeyError("type")
    t = d["type"]
    if isinstance(t, str):
        c = d.get("ctx")
        if "ctx" in d and not isinstance(c, dict):
            raise not_a(c, "dict")
        t = error_type(t, c)
    elif isinstance(t, PydanticCustomError):
        t = t._as_type()
    else:
        raise TypeError("`type` should be a `str` or `PydanticCustomError`")
    loc = None
    if "loc" in d:
        loc = d["loc"]
        if not isinstance(loc, (tuple, list)):
            raise TypeError("Location must be a list or tuple of strings and ints")
        loc = [loc_item(x) for x in loc]
        loc.reverse()
    return Line(t, d.get("input"), loc or None)


def line_dict(e, prefix, json, include_context=True, include_input=True):
    t = e.type
    d = {"type": t.name, "loc": tuple(reversed(e.loc)) if e.loc else (), "msg": t.render(json)}
    if include_input:
        d["input"] = e.input
    if include_context:
        c = t.as_context()
        if c is not None:
            d["ctx"] = c
    if prefix is not None and not isinstance(t, CustomType):
        d["url"] = prefix + t.name
    return d


def line_text(e, prefix, json, hide):
    t = e.type
    try:
        msg = t.render(json)
    except Exception as x:
        msg = f"(error rendering message: {type(x).__name__}: {x})"
    out = f"{loc_text(e.loc)}\n" if e.loc else ""
    out += f"  {msg} [type={t.name}"
    if not hide and t.name != "default_factory_not_called":
        out += f", input_value={truncated(safe_repr(e.input))}"
        try:
            out += f", input_type={type(e.input).__qualname__}"
        except Exception:
            pass
    out += "]"
    if prefix is not None and not isinstance(t, CustomType):
        out += f"\n    For further information visit {prefix}{t.name}"
    return out


def lines_text(lines, json, prefix, hide):
    return "\n".join([line_text(e, prefix, json, hide) for e in lines])


class SchemaError(Exception):
    __module__ = "pydantic_core._pydantic_core"
    _message = None
    _lines = None

    def __new__(cls, message):
        self = Exception.__new__(cls, message)
        _need_str(message)
        self._message = message
        return self

    def __init__(self, *args, **kwargs):
        pass

    def error_count(self):
        return 0 if self._lines is None else self._lines.error_count()

    def errors(self):
        return [] if self._lines is None else self._lines.errors(include_url=False, include_context=False)

    def __str__(self):
        return self._message if self._lines is None else self._lines._display("Invalid Schema:", False)

    def __repr__(self):
        return f"SchemaError({_debug(self._message)})" if self._lines is None else self.__str__()


def _debug(s):
    """A text as {:?} of Rust writes it."""
    out = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t").replace("\0", "\\0")
    return f'"{out}"'


def schema_error(lines):
    e = SchemaError("<ValidationError>")
    e.args = ()
    e._lines = ValidationError("Schema", lines)
    return e


class ValidationError(ValueError):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_lines", "_title", "_input_type", "_hide")

    def __new__(cls, title, line_errors, input_type="python", hide_input=False):
        self = ValueError.__new__(cls, title, line_errors, input_type, hide_input)
        for e in line_errors:
            if not isinstance(e, Line):
                raise not_a(e, "PyLineError")
        self._lines = line_errors
        self._title = title
        self._input_type = input_type_of(input_type)
        self._hide = hide_input
        return self

    def __init__(self, *args, **kwargs):
        pass

    @classmethod
    def from_exception_data(cls, title, line_errors, input_type="python", hide_input=False):
        if not isinstance(line_errors, list):
            raise not_a(line_errors, "list")
        return cls(title, [line_of(e) for e in line_errors], input_type_of(input_type), hide_input)

    @property
    def title(self):
        return self._title

    def error_count(self):
        return len(self._lines)

    def errors(self, *, include_url=True, include_context=True, include_input=True):
        prefix, json = url_prefix(include_url), self._input_type == "json"
        return [line_dict(e, prefix, json, include_context, include_input) for e in self._lines]

    def json(self, *, indent=None, include_url=True, include_context=True, include_input=True):
        from ._serializers import error_json
        prefix, json = url_prefix(include_url), self._input_type == "json"
        rows = []
        for e in self._lines:
            d = line_dict(e, prefix, json, include_context, include_input)
            if prefix is not None:
                d["url"] = prefix + e.type.name
            rows.append(d)
        return error_json(rows, indent)

    def _display(self, start, hide):
        text = lines_text(self._lines, self._input_type == "json", url_prefix(include_url_env()), hide)
        if start is not None:
            return f"{start}\n{text}"
        n = len(self._lines)
        return f"{n} validation error{'' if n == 1 else 's'} for {self._title}\n{text}"

    def __repr__(self):
        return self._display(None, self._hide)

    def __str__(self):
        return self.__repr__()

    def __reduce__(self):
        errors = self.errors(include_url=include_url_env())
        for e, d in zip(self._lines, errors):
            t = e.type
            if isinstance(t, CustomType):
                d["type"] = PydanticCustomError(t.name, t.message_template, t.context)
        return type(self).from_exception_data, (self._title, errors, self._input_type, self._hide)

    def _add_cause(self):
        """The exceptions of the user's validators, as a group."""
        causes = []
        for e in self._lines:
            if e.type.name in ("value_error", "assertion_error") and e.type.values:
                x = e.type.values["error"]
                try:
                    x.add_note(f"\nPydantic: cause of loc: {loc_text(e.loc) if e.loc else 'root'}")
                except Exception:
                    continue
                causes.append(x)
        if causes:
            self.__cause__ = BaseExceptionGroup("Pydantic User Code Exceptions", causes)


def validation_error(title, lines, input_type, hide, cause):
    """input_type: 0 python, 1 json, 2 string."""
    input_type = ("python", "json", "string")[input_type]
    e = ValidationError(title, lines, input_type, hide)
    e.args = ()
    if cause:
        e._add_cause()
    return e


def omit_error():
    return SchemaError("Uncaught Omit error, please check your usage of `default` validators.")


def use_default_error():
    return SchemaError("Uncaught `PydanticUseDefault` exception: the error was raised in a field validator and no default value is available for that field.")


class PydanticOmit(Exception):
    __module__ = "pydantic_core._pydantic_core"

    def __new__(cls):
        return Exception.__new__(cls)

    def __str__(self):
        return "PydanticOmit()"

    __repr__ = __str__


class PydanticUseDefault(Exception):
    __module__ = "pydantic_core._pydantic_core"

    def __new__(cls):
        return Exception.__new__(cls)

    def __str__(self):
        return "PydanticUseDefault()"

    __repr__ = __str__


def not_a(v, want):
    """What a wrong argument raises."""
    return TypeError(f"'None' is not an instance of '{want}'" if v is None else f"'{type(v).__name__}' object is not an instance of '{want}'")


def _need_str(v):
    if not isinstance(v, str):
        raise not_a(v, "str")


def _need_dict(v):
    if v is not None and not isinstance(v, dict):
        raise not_a(v, "dict")


class PydanticCustomError(ValueError):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_type", "_template", "_context")

    def __new__(cls, error_type, message_template, context=None, /):
        self = ValueError.__new__(cls)
        _need_str(error_type)
        _need_str(message_template)
        _need_dict(context)
        self._type = error_type
        self._template = message_template
        self._context = context
        return self

    def __init__(self, *args, **kwargs):
        ValueError.__init__(self, *args, **kwargs)

    @property
    def type(self):
        return self._type

    @property
    def message_template(self):
        return self._template

    @property
    def context(self):
        return self._context

    def message(self):
        return format_message(self._template, self._context)

    def __str__(self):
        return self.message()

    def __repr__(self):
        return f"{self.message()} [type={self._type}, context={self._context}]"

    def __reduce__(self):
        args = self.args
        if not args:
            args = (self._type, self._template) if self._context is None else (self._type, self._template, self._context)
        d = getattr(self, "__dict__", None)
        return (self.__class__, args, d) if d else (self.__class__, args)

    def _as_type(self):
        return CustomType(self._type, self._template, self._context)


class PydanticKnownError(ValueError):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_known",)

    def __new__(cls, error_type, context=None, /, *_, make=error_type):
        self = ValueError.__new__(cls)
        _need_str(error_type)
        _need_dict(context)
        self._known = make(error_type, context)
        return self

    def __init__(self, *args, **kwargs):
        ValueError.__init__(self, *args, **kwargs)

    @property
    def type(self):
        return self._known.name

    @property
    def message_template(self):
        return self._known.template()

    @property
    def context(self):
        return self._known.as_context()

    def message(self):
        return self._known.render()

    def __str__(self):
        return self.message()

    def __repr__(self):
        return f"{self.message()} [type={self._known.name}, context={self.context}]"


class PydanticSerializationError(ValueError):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_message",)

    def __new__(cls, message, /):
        self = ValueError.__new__(cls, message)
        _need_str(message)
        self._message = message
        return self

    def __init__(self, *args):
        pass

    def __str__(self):
        return self._message

    def __repr__(self):
        return f"PydanticSerializationError({self._message})"


class PydanticSerializationUnexpectedValue(ValueError):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_message", "_union", "_field_name", "_field_type", "_input")

    def __new__(cls, /, *args):
        if len(args) > 4:
            raise TypeError(f"PydanticSerializationUnexpectedValue.__new__() takes from 0 to 4 positional arguments but {len(args)} were given")
        self = ValueError.__new__(cls, *args)
        message, field_name, field_type, input_value = (*args, None, None, None, None)[:4]
        for v in (message, field_name, field_type):
            if v is not None:
                _need_str(v)
        self._message = message
        self._union = None
        self._field_name = field_name
        self._field_type = field_type
        self._input = input_value
        return self

    def __init__(self, *args):
        pass

    def _text(self):
        if self._union is not None:         # what the choices of a union said: put together only when somebody reads it
            return "\n".join([f"{type(e).__name__}: {e}" for e in self._union])
        return self._message

    def __str__(self):
        m = self._text() or ""
        if self._field_type is not None:
            if m:
                m += ": "
            m += f"Expected `{self._field_type}`"
            if self._input is not None:
                m += " - serialized value may not be as expected"
        if self._input is not None:
            start = f" [field_name='{self._field_name}', " if self._field_name is not None else " ["
            m += f"{start}input_value={truncated(safe_repr(self._input))}, input_type={type(self._input).__name__}]"
        return m or "Unexpected Value"

    def __repr__(self):
        return f"PydanticSerializationUnexpectedValue({self.__str__()})"

    def __reduce__(self):
        args = self.args or (self._text(), self._field_name, self._field_type, self._input)
        d = getattr(self, "__dict__", None)
        return (self.__class__, args, d) if d else (self.__class__, args)


def union_unexpected(errors):
    e = PydanticSerializationUnexpectedValue()
    e.args = ()
    e._union = errors
    return e
