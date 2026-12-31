"""The validators of single values."""
from datetime import date, datetime, time, timedelta, timezone
from math import floor, isfinite
from time import localtime
import uuid

from . import _dates as D
from ._build import class_repr, is_strict, need, option
from ._errors import ErrorType, SchemaError, ValError, bad, rust_float
from ._input import (LAX, PYTHON, STRICT, State, err_text, v_bool, v_bytes, v_complex, v_date, v_datetime, v_float, v_fraction, v_int, v_str, v_time,
                     v_timedelta)
from ._json import plain


class Validator:
    __slots__ = ()
    kind = ""
    plain = 0                           # the values taken as they are, by their exact type: 1 None, 2 bool, 4 int, 8 float, 16 str

    def get_name(self):
        return self.kind

    def default_value(self, loc, st):
        """Some default as (value,), None without one."""
        return None

    def validate_assignment(self, obj, name, value, st):
        raise TypeError(f"validate_assignment is not supported for {self.get_name()}")


class NoneValidator(Validator):
    __slots__ = ()
    kind = "none"
    plain = 1

    def validate(self, v, st):
        if v is None:
            return None
        raise bad("none_required", v)


class AnyValidator(Validator):
    __slots__ = ()
    kind = "any"

    def validate(self, v, st):
        if 1 < st.exact:
            st.exact = 1
        return plain(v) if st.repeated and st.kind == 1 else v


class EllipsisValidator(Validator):
    __slots__ = ()
    kind = "ellipsis"

    def validate(self, v, st):
        if v is ...:
            return v
        raise bad("ellipsis_error", v)


class CallableValidator(Validator):
    __slots__ = ()
    kind = "callable"

    def validate(self, v, st):
        st.floor(LAX)
        if st.kind == PYTHON and callable(v):
            return v
        raise bad("callable_type", v)


class _Strict(Validator):
    __slots__ = ("strict",)

    def __init__(self, schema, config):
        self.strict = is_strict(schema, config)


class BoolValidator(_Strict):
    __slots__ = ()
    kind = "bool"
    plain = 2

    def validate(self, v, st):
        return v_bool(v, self.strict if st.strict is None else st.strict, st)


class ComplexValidator(_Strict):
    __slots__ = ()
    kind = "complex"

    def validate(self, v, st):
        return v_complex(v, self.strict if st.strict is None else st.strict, st)


class IntValidator(_Strict):
    __slots__ = ()
    kind = "int"
    plain = 4

    def validate(self, v, st):
        if type(v) is int and st.kind != 2:
            return v
        return v_int(v, self.strict if st.strict is None else st.strict, st)


LIMITS = ("multiple_of", "le", "lt", "ge", "gt")
NAMES = {"le": "less_than_equal", "lt": "less_than", "ge": "greater_than_equal", "gt": "greater_than"}


def _limit(schema, key, read, what):
    """The value of a limit in the schema, read as the values are."""
    v = schema.get(key)
    if v is None:
        return None
    try:
        return read(v)
    except ValError:
        raise ValueError(f"'{key}' must be coercible to {what}") from None


def over(x, le, lt, ge, gt, v, text=None):
    """Raises the error of the first limit that x doesn't respect. NaN respects none."""
    if le is not None and not x <= le:
        k, c = "le", le
    elif lt is not None and not x < lt:
        k, c = "lt", lt
    elif ge is not None and not x >= ge:
        k, c = "ge", ge
    elif gt is not None and not x > gt:
        k, c = "gt", gt
    else:
        return
    raise bad(NAMES[k], v, {k: c if text is None else text(c)})


class ConstrainedInt(_Strict):
    __slots__ = LIMITS
    kind = "constrained-int"

    def __init__(self, schema, config):
        _Strict.__init__(self, schema, config)
        py = State()
        for k in LIMITS:
            setattr(self, k, _limit(schema, k, lambda x: v_int(x, False, py), "an integer"))
        if self.multiple_of is not None and self.multiple_of <= 0:
            raise ValueError("'multiple_of' must be a finite number greater than 0")

    def validate(self, v, st):
        n = v_int(v, self.strict if st.strict is None else st.strict, st)
        if type(n) is not int:
            try:
                x = n.__index__()
            except Exception:
                raise bad("int_parsing_size", n) from None
        else:
            x = n
        m = self.multiple_of
        if m is not None and x % m:
            raise bad("multiple_of", v, {"multiple_of": m})
        over(x, self.le, self.lt, self.ge, self.gt, v)
        return n


class FloatValidator(_Strict):
    __slots__ = ("allow", "plain")
    kind = "float"

    def __init__(self, schema, config):
        _Strict.__init__(self, schema, config)
        self.allow = option(schema, config, "allow_inf_nan") is not False
        self.plain = 8 if self.allow and type(self) is FloatValidator else 0

    def validate(self, v, st):
        r = v_float(v, self.strict if st.strict is None else st.strict, st)
        if not self.allow and not isfinite(r):
            raise bad("finite_number", v)
        return r


def _a_float(x):
    if x is None:
        return None
    if isinstance(x, (str, bytes)):
        raise TypeError("must be real number, not " + type(x).__name__)
    return float(x)


class ConstrainedFloat(FloatValidator):
    __slots__ = LIMITS
    kind = "constrained-float"

    def __init__(self, schema, config):
        FloatValidator.__init__(self, schema, config)
        for k in LIMITS:
            setattr(self, k, _a_float(schema.get(k)))
        m = self.multiple_of
        if m is not None and (not isfinite(m) or m <= 0.0):
            raise ValueError("'multiple_of' must be a finite number greater than 0")

    def validate(self, v, st):
        r = FloatValidator.validate(self, v, st)
        m = self.multiple_of
        if m is not None and isfinite(r):
            q = abs(r / m)
            near = (floor(q) + 1 if q - floor(q) >= 0.5 else floor(q)) if q < 4503599627370496.0 else q
            if abs(abs(r) - near * m) > 1e-9:
                raise bad("multiple_of", v, {"multiple_of": m})
        over(r, self.le, self.lt, self.ge, self.gt, v)
        return r


def make_int(schema, config, defs):
    return (IntValidator if all(schema.get(k) is None for k in LIMITS) else ConstrainedInt)(schema, config)


def make_float(schema, config, defs):
    return (FloatValidator if all(schema.get(k) is None for k in LIMITS) else ConstrainedFloat)(schema, config)


def bytes_mode(config, key):
    m = (config or {}).get(key)
    if m is None:
        return "utf8"
    if m not in ("utf8", "base64", "hex"):
        raise SchemaError(f"Invalid bytes serialization mode: `{m}`, expected `utf8`, `base64` or `hex`")
    return m


class BytesValidator(_Strict):
    __slots__ = ("mode", "low", "high")

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        self.mode = bytes_mode(config, "val_json_bytes")
        self.low = schema.get("min_length")
        self.high = schema.get("max_length")

    def get_name(self):
        return "bytes" if self.low is None and self.high is None else "constrained-bytes"

    def validate(self, v, st):
        r = v_bytes(v, self.strict if st.strict is None else st.strict, st, self.mode)
        if self.low is not None and len(r) < self.low:
            raise bad("bytes_too_short", v, {"min_length": self.low})
        if self.high is not None and len(r) > self.high:
            raise bad("bytes_too_long", v, {"max_length": self.high})
        return r


# --- fraction ---

class FractionValidator(_Strict):
    __slots__ = LIMITS
    kind = "fraction"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        py = State()
        for k in LIMITS:
            setattr(self, k, _limit(schema, k, lambda x: v_fraction(x, False, py), "a Fraction instance"))
        if self.multiple_of is not None and not self.multiple_of > 0:
            raise ValueError("'multiple_of' must be greater than 0")

    def validate(self, v, st):
        r = v_fraction(v, self.strict if st.strict is None else st.strict, st)
        m = self.multiple_of
        if m is not None and r % m != 0:
            raise limit_error("multiple_of", "multiple_of", m, v)
        limits(r, self, v)
        return r


def limit_error(name, key, c, v):
    """The error of a limit that isn't a plain number: the message has its text, the context the object."""
    e = bad(name, v, {key: str(c)})
    e.lines[0].type.context = {key: c}
    return e


def limits(x, s, v):
    if s.le is not None and not x <= s.le:
        raise limit_error("less_than_equal", "le", s.le, v)
    if s.lt is not None and not x < s.lt:
        raise limit_error("less_than", "lt", s.lt, v)
    if s.ge is not None and not x >= s.ge:
        raise limit_error("greater_than_equal", "ge", s.ge, v)
    if s.gt is not None and not x > s.gt:
        raise limit_error("greater_than", "gt", s.gt, v)


# --- dates: limits are compared as speedate does, on tuples ---

def temporal_unit(config):
    m = (config or {}).get("val_temporal_unit")
    if m is None:
        return D.INFER
    r = {"seconds": D.SECONDS, "milliseconds": D.MILLISECONDS, "infer": D.INFER}.get(m)
    if r is None:
        raise SchemaError(f"Invalid temporal_unit_mode serialization mode: `{m}`, expected seconds, milliseconds or infer")
    return r


def cut_microseconds(schema, config):
    m = option(schema, config, "microseconds_precision")
    if m is None:
        return True
    m = m.lower()
    if m not in ("truncate", "error"):
        raise SchemaError('Invalid `microseconds_precision`, must be one of "truncate" or "error"')
    return m == "truncate"


def _i32(n):
    if n is not None:
        n = n.__index__()
        if not -0x80000000 <= n < 0x80000000:
            raise OverflowError("Python int too large to convert to C int")
    return n


class Now:
    __slots__ = ("past", "offset")

    def __init__(self, schema, op):
        if op not in ("past", "future"):
            raise SchemaError(f'Invalid now_op "{op}"')
        self.past = op == "past"
        self.offset = _i32(schema.get("now_utc_offset"))

    def now(self):
        off = self.offset
        return datetime.now(timezone(timedelta(0, localtime().tm_gmtoff if off is None else off)))


def _now(schema):
    op = schema.get("now_op")
    return None if op is None else Now(schema, op)


class Zone:
    """naive, aware, or aware with the offset."""
    __slots__ = ("aware", "offset")

    def __init__(self, c):
        self.offset = None
        if isinstance(c, str):
            if c not in ("naive", "aware"):
                raise SchemaError(f'Invalid tz_constraint "{c}"')
            self.aware = c == "aware"
        else:
            self.aware = True
            self.offset = _i32(c)

    def check(self, off, v):
        if self.aware:
            if off is None:
                raise bad("timezone_aware", v)
            if self.offset is not None and self.offset != off:
                raise bad("timezone_offset", v, {"tz_expected": self.offset, "tz_actual": off})
        elif off is not None:
            raise bad("timezone_naive", v)


def _zone(schema):
    c = schema.get("tz_constraint")
    return None if c is None else Zone(c)


def _order(a, b):
    return 0 if a == b else -1 if a < b else 1


def _raw_time(t, dt=None):
    return (t.hour * 3600 + t.minute * 60 + t.second, t.microsecond, D.offset_of(t, dt))


def _time_order(a, b):
    if a[2] is not None and b[2] is not None:
        return _order((a[0] - a[2], a[1]), (b[0] - b[2], b[1]))
    return _order(a[:2], b[:2])


def _raw_datetime(d):
    return (d.toordinal(),) + _raw_time(d, d)


def _datetime_order(a, b):
    if a[3] is not None and b[3] is not None:
        return _order((a[0] * 86400 + a[1] - a[3], a[2]), (b[0] * 86400 + b[1] - b[3], b[2]))
    return _order(a[:3], b[:3])


def _check(limits, raw, order, v):
    """limits: (key, raw limit, its text)."""
    for k, c, text in limits:
        o = order(raw, c)
        if not (o <= 0 if k == "le" else o < 0 if k == "lt" else o >= 0 if k == "ge" else o > 0):
            raise bad(NAMES[k], v, {k: text})


def _limits(schema, read, what, raw, text):
    r = []
    for k in ("le", "lt", "ge", "gt"):
        c = _limit(schema, k, read, what)
        if c is not None:
            r.append((k, raw(c), text(c)))
    return r


def _renamed(e, old, new):
    """True if an error is of the type old, which becomes new."""
    found = False
    for x in e.lines:
        if x.type.name == old:
            x.type = ErrorType(new if x.type.values != YEAR_0 else "date_parsing" if old == "datetime_parsing" else "datetime_parsing", x.type.values)
            found = True
    return found


YEAR_0 = {"error": "year 0 is out of range"}         # read well, but Python has no such year


class DateValidator(_Strict):
    __slots__ = ("unit", "limits", "today")
    kind = "date"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        py = State()
        self.limits = _limits(schema, lambda x: v_date(x, False, py, D.INFER), "a date instance", lambda d: (d.year, d.month, d.day), D.date_text)
        self.today = _now(schema)
        self.unit = temporal_unit(config)

    def validate(self, v, st):
        strict = self.strict if st.strict is None else st.strict
        try:
            r = v_date(v, strict, st, self.unit)
        except ValError as e:
            if strict or e.lines[0].type.values == YEAR_0:
                raise
            st.floor(LAX)
            r = self.from_datetime(v, st)
            if r is None:
                raise e from None
        if self.limits or self.today is not None:
            raw = (r.year, r.month, r.day)
            _check(self.limits, raw, _order, v)
            n = self.today
            if n is not None:
                t = n.now()
                o = _order(raw, (t.year, t.month, t.day))
                if not (o < 0 if n.past else o > 0):
                    raise bad("date_past" if n.past else "date_future", v)
        return r

    def from_datetime(self, v, st):
        try:
            d = v_datetime(v, False, st, True, self.unit)
        except ValError as e:
            if _renamed(e, "datetime_parsing", "date_from_datetime_parsing"):
                raise
            return None
        if d.hour or d.minute or d.second or d.microsecond:
            raise bad("date_from_datetime_inexact", v)
        return date(d.year, d.month, d.day)


class TimeValidator(_Strict):
    __slots__ = ("cut", "limits", "zone")
    kind = "time"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        py = State()
        self.limits = _limits(schema, lambda x: v_time(x, False, py, False), "a time instance", _raw_time, lambda t: D.time_text(t, D.offset_of(t)))
        self.zone = _zone(schema)
        self.cut = cut_microseconds(schema, config)

    def validate(self, v, st):
        r = v_time(v, self.strict if st.strict is None else st.strict, st, self.cut)
        if self.limits or self.zone is not None:
            raw = _raw_time(r)
            _check(self.limits, raw, _time_order, v)
            if self.zone is not None:
                self.zone.check(raw[2], v)
        return r


class DateTimeValidator(_Strict):
    __slots__ = ("cut", "unit", "limits", "zone", "now")
    kind = "datetime"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        py = State()
        self.limits = _limits(schema, lambda x: v_datetime(x, False, py, True, D.INFER), "a datetime instance", _raw_datetime,
                              lambda d: D.date_text(d) + "T" + D.time_text(d, D.offset_of(d, d)))
        self.now = _now(schema)
        self.zone = _zone(schema)
        self.cut = cut_microseconds(schema, config)
        self.unit = temporal_unit(config)

    def validate(self, v, st):
        strict = self.strict if st.strict is None else st.strict
        try:
            r = v_datetime(v, strict, st, self.cut, self.unit)
        except ValError as e:
            if strict or e.lines[0].type.values == YEAR_0:
                raise
            st.floor(LAX)
            r = self.from_date(v, st)
            if r is None:
                raise e from None
        if self.limits or self.now is not None or self.zone is not None:
            try:
                raw = _raw_datetime(r)
            except Exception as e:
                raise bad("datetime_object_invalid", v, {"error": err_text(e)}) from None
            _check(self.limits, raw, _datetime_order, v)
            n = self.now
            if n is not None:
                o = _datetime_order(raw, _raw_datetime(n.now()))
                if not (o < 0 if n.past else o > 0):
                    raise bad("datetime_past" if n.past else "datetime_future", v)
            if self.zone is not None:
                self.zone.check(raw[3], v)
        return r

    def from_date(self, v, st):
        try:
            d = v_date(v, False, st, D.INFER)
        except ValError as e:
            if _renamed(e, "date_parsing", "datetime_from_date_parsing"):
                raise
            return None
        return datetime(d.year, d.month, d.day)


def _human(d):
    """A duration in words."""
    r = []
    s = d.seconds
    for n, w in ((d.days, "day"), (s // 3600, "hour"), (s // 60 % 60, "minute"), (s % 60, "second"), (d.microseconds, "microsecond")):
        if n:
            r.append(f"{n} {w}{'' if n == 1 else 's'}")
    return " and ".join(r) or "0 seconds"


def _plain_delta(d):
    """The duration without its class: a subclass may have its own total_seconds()."""
    if type(d) is timedelta:
        return d
    s = d.total_seconds()
    if s != s:
        raise ValueError("NaN values not permitted")
    return D.duration_from_float(s)


class TimeDeltaValidator(_Strict):
    __slots__ = ("cut", "multiple", "limits")
    kind = "timedelta"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        py = State()

        def read(x):
            return _plain_delta(v_timedelta(x, False, py, False))
        self.multiple = _limit(schema, "multiple_of", read, "a timedelta instance")
        if self.multiple is not None and self.multiple <= timedelta(0):
            raise ValueError("'multiple_of' must be greater than 0")
        self.limits = _limits(schema, read, "a timedelta instance", lambda d: d, _human)
        self.cut = cut_microseconds(schema, config)

    def validate(self, v, st):
        r = v_timedelta(v, self.strict if st.strict is None else st.strict, st, self.cut)
        if self.limits or self.multiple is not None:
            raw = _plain_delta(r)
            m = self.multiple
            if m is not None and raw % m:
                raise bad("multiple_of", r, {"multiple_of": _human(m)})
            _check(self.limits, raw, _order, r)
        return r


# --- classes ---

class IsInstanceValidator(Validator):
    __slots__ = ("cls", "text")

    def __init__(self, schema, config, defs=None):
        self.cls = need(schema, "cls")
        try:
            isinstance("cls", self.cls)
        except Exception:
            raise SchemaError("'cls' must be valid as the first argument to 'isinstance'") from None
        self.text = class_repr(schema, self.cls)

    def get_name(self):
        return f"is-instance[{self.text}]"

    def validate(self, v, st):
        if st.kind:
            raise bad("needs_python_object", v, {"method_name": "isinstance"})
        if isinstance(v, self.cls):
            return v
        raise bad("is_instance_of", v, {"class": self.text})


class IsSubclassValidator(Validator):
    __slots__ = ("cls", "text")

    def __init__(self, schema, config, defs=None):
        self.cls = need(schema, "cls")
        if not isinstance(self.cls, type):
            raise TypeError(f"'{type(self.cls).__name__}' object is not an instance of 'type'")
        self.text = class_repr(schema, self.cls)

    def get_name(self):
        return f"is-subclass[{self.text}]"

    def validate(self, v, st):
        if st.kind:
            raise bad("needs_python_object", v, {"method_name": "issubclass"})
        if isinstance(v, type) and issubclass(v, self.cls):
            return v
        raise bad("is_subclass_of", v, {"class": self.text})
