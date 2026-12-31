"""What the serializers share: the state of a run, the writer of JSON, include/exclude, the modes of the config."""
import warnings as _warnings
from base64 import urlsafe_b64encode
from datetime import date as _date, datetime as _datetime, timedelta as _timedelta
from json.encoder import encode_basestring as _quote, encode_basestring_ascii as _quote_ascii

from ._build import RECURSION_LIMIT
from ._dates import date_text, duration_text, half_away, offset_of, time_text
from ._errors import PydanticSerializationError, PydanticSerializationUnexpectedValue, SchemaError, not_a
from ._input import err_text, float_text

NONE, STRICT, LAX = 0, 1, 2


class SerErr(Exception):
    """An error met while writing JSON that is not an exception of Python: a text, or one of the two marked kinds."""

    def __init__(self, kind, message=None):
        Exception.__init__(self, message)
        self.kind = kind
        self.message = message

    def exception(self):
        if self.kind == UNEXPECTED:
            return PydanticSerializationUnexpectedValue(None, None, None, None)
        return PydanticSerializationError(self.message if self.kind == FAILED else f"Error serializing to JSON: {self.message}")


TEXT, UNEXPECTED, FAILED = 0, 1, 2


class State:
    """One run. The scoped fields (model .. check) are put back by who changes them; after an error, by who catches it: see mark()."""
    __slots__ = ("mode", "json", "by_alias", "exclude_unset", "exclude_defaults", "exclude_none", "exclude_computed_fields", "round_trip", "unknown",
                 "fallback", "as_any", "polymorphic", "context", "config", "warn", "warnings", "guard", "model", "field_name", "check", "include", "exclude")

    def __init__(self, config, warn, mode, by_alias, exclude_unset, exclude_defaults, exclude_none, exclude_computed_fields, round_trip, unknown, fallback,
                 as_any, polymorphic, context, include, exclude):
        self.config = config
        self.warn = warn
        self.warnings = []
        self.mode = mode
        self.json = mode == "json"
        self.by_alias = by_alias
        self.exclude_unset = exclude_unset
        self.exclude_defaults = exclude_defaults
        self.exclude_none = exclude_none
        self.exclude_computed_fields = exclude_computed_fields
        self.round_trip = round_trip
        self.unknown = unknown
        self.fallback = fallback
        self.as_any = as_any
        self.polymorphic = polymorphic
        self.context = context
        self.guard = {}
        self.model = self.field_name = None
        self.check = NONE
        self.include = include
        self.exclude = exclude

    def copy(self):
        s = State(self.config, self.warn, self.mode, self.by_alias, self.exclude_unset, self.exclude_defaults, self.exclude_none, self.exclude_computed_fields,
                  self.round_trip, self.unknown, self.fallback, self.as_any, self.polymorphic, self.context, self.include, self.exclude)
        s.warnings = self.warnings.copy()
        s.guard = self.guard.copy()
        s.model = self.model
        s.field_name = self.field_name
        s.check = self.check
        return s

    def mark(self):
        return self.model, self.field_name, self.include, self.exclude, self.config, self.check, len(self.guard)

    def reset(self, mark):
        self.model, self.field_name, self.include, self.exclude, self.config, self.check, n = mark
        g = self.guard
        while len(g) > n:
            g.popitem()

    # --- recursion: a value inside itself, or too deep ---

    def enter(self, v, node):
        key = (id(v), node)
        g = self.guard
        if key in g:
            raise ValueError("Circular reference detected (id repeated)")
        if len(g) >= RECURSION_LIMIT:
            raise too_deep()
        g[key] = None
        return key

    # --- values that are not what the schema says ---

    def mismatch(self, name, v):
        if v is None:
            return
        if self.check:
            raise PydanticSerializationUnexpectedValue(None, self.field_name, name, v)
        if self.warn:
            self.warnings.append(PydanticSerializationUnexpectedValue(None, self.field_name, name, v))

    def mismatch_json(self, name, v):
        if v is not None and self.check:
            raise SerErr(UNEXPECTED)
        self.mismatch(name, v)

    def add_warning(self, w):
        if self.warn:
            self.warnings.append(w)

    def note(self, text):
        self.add_warning(unexpected(text))

    def finish(self):
        """Called by the method the program called: the warning is put on the program's line."""
        if self.warn and self.warnings:
            text = "Pydantic serializer warnings:\n  " + "\n  ".join([repr(w) for w in self.warnings])
            if self.warn == 1:
                _warnings.warn(text, UserWarning, stacklevel=3)
            else:
                raise PydanticSerializationError(text)


def too_deep():
    return ValueError("Maximum serialization depth exceeded")


def unexpected(text, field_name=None, field_type=None, value=None):
    return PydanticSerializationUnexpectedValue(text, field_name, field_type, value)


def warn_mode(w):
    if isinstance(w, bool):
        return 1 if w else 0
    if isinstance(w, str):
        if w in WARN_MODES:
            return WARN_MODES[w]
        raise ValueError(BAD_WARNINGS)
    raise TypeError(BAD_WARNINGS)


WARN_MODES = {"none": 0, "warn": 1, "error": 2}
BAD_WARNINGS = "Invalid warnings parameter, should be `'none'`, `'warn'`, `'error'` or a `bool`"


# --- JSON ---

class Writer:
    """Pieces of JSON. nl is what goes before an item: nothing, or a new line and its indentation."""
    __slots__ = ("out", "put", "ind", "nl", "colon", "ascii", "compact")

    def __init__(self, indent, ensure_ascii):
        self.out = []
        self.put = self.out.append
        self.ind = "" if indent is None else " " * indent
        self.nl = "" if indent is None else "\n"
        self.colon = ":" if indent is None else ": "
        self.ascii = ensure_ascii
        self.compact = indent is None and not ensure_ascii

    def string(self, s):
        if s.isascii():
            self.put(_quote(s))
            return
        s.encode()                          # half a surrogate pair is not text
        if not self.ascii:
            self.put(_quote(s))
        elif "\x7f" in s:                   # the only ASCII one that json writes in another way
            self.put('"' + "\x7f".join([_quote_ascii(x)[1:-1] for x in s.split("\x7f")]) + '"')
        else:
            self.put(_quote_ascii(s))

    def open(self, c):
        self.put(c)
        self.nl += self.ind

    def close(self, c, any_item):
        if self.ind:
            self.nl = self.nl[:-len(self.ind)]
        if any_item:
            self.put(self.nl)
        self.put(c)

    def text(self):
        return "".join(self.out)


def digits(i):
    """The digits of an int, however many."""
    try:
        return int.__repr__(i)
    except ValueError:
        if i < 0:
            return "-" + digits(-i)
        a, b = divmod(i, 10 ** 4000)
        return digits(a) + f"{b:04000}"


def json_float(x):
    if x != x:
        return "NaN"
    s = float.__repr__(x)
    if "e-" in s:
        m, _, e = s.partition("e-")
        if e == "05":
            neg = m.startswith("-")
            return f"{'-' if neg else ''}0.0000{m.lstrip('-').replace('.', '')}"
        return f"{m}e-{e.lstrip('0')}"
    return {"inf": "Infinity", "-inf": "-Infinity"}.get(s, s) if s[-1] == "f" else s


def write_json(run, v, st, indent=None, ensure_ascii=False):
    """The JSON text of a value; run is infer_json or the json method of a serializer."""
    w = Writer(indent, ensure_ascii)
    try:
        run(v, w, st)
        return w.text()
    except SerErr as e:
        x = e.exception()
    except Exception as e:
        x = PydanticSerializationError(f"Error serializing to JSON: {err_text(e)}")
    raise x


# --- the modes of the config ---

def _one_of(name, values):
    text = " or ".join(values)

    def check(s):
        if s is None:
            return values[0]
        if not isinstance(s, str):
            raise not_a(s, "str")
        if s not in values:
            raise SchemaError(f"Invalid {name} serialization mode: `{s}`, expected {text}")
        return s
    return check


timedelta_mode = _one_of("TimedeltaMode", ("iso8601", "float"))
temporal_mode = _one_of("TemporalMode", ("iso8601", "seconds", "milliseconds"))
bytes_mode = _one_of("BytesMode", ("utf8", "base64", "hex"))
inf_nan_mode = _one_of("InfNanMode", ("null", "constants", "strings"))


def temporal_of(config):
    return temporal_mode(config.get("ser_json_temporal") if config else None)


def timedelta_of(config):
    if config and "ser_json_temporal" in config:
        return temporal_of(config)
    return "seconds" if timedelta_mode(config.get("ser_json_timedelta") if config else None) == "float" else "iso8601"


def bytes_of(config):
    return bytes_mode(config.get("ser_json_bytes") if config else None)


def inf_nan_of(config):
    return inf_nan_mode(config.get("ser_json_inf_nan") if config else None)


class Modes:
    __slots__ = ("temporal", "timedelta", "bytes", "inf_nan")

    def __init__(self, temporal, timedelta, bytes, inf_nan):
        self.temporal = temporal
        self.timedelta = timedelta
        self.bytes = bytes
        self.inf_nan = inf_nan


def modes_of(config):
    return Modes(temporal_of(config), timedelta_of(config), bytes_of(config), inf_nan_of(config))


def modes_from(timedelta, temporal, bytes, inf_nan):
    t = temporal_mode(temporal)
    d = ("seconds" if timedelta_mode(timedelta) == "float" else "iso8601") if t == "iso8601" else t
    return Modes(t, d, bytes_mode(bytes), inf_nan_mode(inf_nan))


# --- dates and bytes, a text or a number ---

def _clock_seconds(t):
    return t.hour * 3600 + t.minute * 60 + t.second


def datetime_out(v, mode):
    off = offset_of(v, v)
    if mode == "iso8601":
        return v.isoformat() if off is None and type(v) is _datetime else f"{date_text(v)}T{time_text(v, off)}"
    s = (v.toordinal() - 719163) * 86400 + _clock_seconds(v) - (off or 0)
    return float(s) + v.microsecond / 1000000.0 if mode == "seconds" else s * 1000.0 + v.microsecond / 1000.0


def date_out(v, mode):
    if mode == "iso8601":
        return v.isoformat() if type(v) is _date else date_text(v)
    s = (v.toordinal() - 719163) * 86400
    return float(s if mode == "seconds" else s * 1000)


def time_out(v, mode):
    if mode == "iso8601":
        return time_text(v, offset_of(v))
    if mode == "seconds":
        return _clock_seconds(v) + v.microsecond / 1000000.0
    return _clock_seconds(v) * 1000.0 + v.microsecond / 1000.0


def timedelta_out(v, mode):
    if type(v) is not _timedelta:           # those of other libraries know their length better than their fields say
        s = float(v.total_seconds())
        if mode != "iso8601":
            return s if mode == "seconds" else s / 1000.0      # sic: pydantic_core divides
        if s != s:
            raise ValueError("NaN values not permitted")
        x = abs(s)
        d = _timedelta(int(x / 86400.0), int(x) % 86400, half_away(x % 1.0 * 1000000.0))
        return duration_text(-d if s < 0 else d)
    if mode == "iso8601":
        return duration_text(v)
    s = 86400 * v.days + v.seconds
    us = s * 1000000 + v.microseconds
    if -0x8000000000000000 <= s * 1000000 <= 0x7fffffffffffffff:
        return float(us) / (1000000.0 if mode == "seconds" else 1000.0)
    return float(s) + v.microseconds / 1000000.0 if mode == "seconds" else s * 1000.0 + v.microseconds / 1000.0


def key_text(x):
    """What a date gives, as a key: a number is written as Rust does."""
    return x if type(x) is str else float_text(x)


def put_value(w, x):
    """What a date gives, in JSON."""
    if type(x) is str:
        w.string(x)
    else:
        w.put(json_float(x))


def _utf8_error(b):
    """Where the text stops being UTF-8: start, end, and if it is only cut."""
    try:
        b.decode()
    except UnicodeDecodeError as e:
        return e.start, e.end, e.reason == "unexpected end of data"


def bytes_out(b, mode):
    if mode == "utf8":
        try:
            return b.decode()
        except UnicodeDecodeError as e:
            x = UnicodeDecodeError("utf-8", bytes(b), e.start, e.end, "invalid utf-8")
        raise x
    return urlsafe_b64encode(b).decode() if mode == "base64" else b.hex()


def bytes_json(b, mode):
    if mode == "utf8":
        bad = _utf8_error(b)
        if bad is not None:
            start, end, cut = bad
            raise SerErr(TEXT, f"incomplete utf-8 byte sequence from index {start}" if cut
                         else f"invalid utf-8 sequence of {end - start} bytes from index {start}")
    return bytes_out(b, mode)


def lossy(s):
    return s if s.isascii() else s.encode("utf-8", "surrogatepass").decode("utf-8", "replace")


def complex_text(z):
    s = f"{float_text(z.imag)}j"
    if z.real != 0.0:
        s = f"{float_text(z.real)}{'' if s.startswith('-') else '+'}{s}"
    return s


def uuid_text(v):
    h = f"{v.int:032x}"
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


# --- include and exclude ---

ALL = (None, None)


def _ellipsis_like(v):
    return v is ... or v is True


def _dict_of(v):
    if isinstance(v, dict):
        return dict(v)
    if isinstance(v, set):
        return {x: ... for x in v}
    raise TypeError("`include` and `exclude` must be of type `dict[str | int, <recursive> | ...] | set[str | int | ...]`")


def _merged(items, every):
    items = dict(items)
    if isinstance(every, dict):
        for k, x in every.items():
            if k in items:
                i = items[k]
                if _ellipsis_like(i):
                    continue
                i = _dict_of(i)
                if not _ellipsis_like(x):
                    items[k] = _merged(i, x)
            else:
                items[k] = x
    elif isinstance(every, set):
        for x in every:
            if x not in items:
                items[x] = ...
    else:
        raise TypeError("'__all__' key of `include` and `exclude` must be of type `dict[str | int, <recursive> | ...] | set[str | int | ...]`")
    return items


def _find(d, key):
    """The value for the key, with that of __all__ mixed in; NOTHING without both."""
    a = d.get(key, NOTHING)
    b = d.get("__all__", NOTHING)
    if a is NOTHING:
        return b
    if b is NOTHING or _ellipsis_like(a) or _ellipsis_like(b):
        return a
    return _merged(_dict_of(a), b)


NOTHING = object()


def _contains(c, key):
    """If a container has the key or __all__; None if it cannot say."""
    if isinstance(c, set):
        return key in c or "__all__" in c
    try:
        f = c.__contains__
    except Exception:
        return None
    try:
        r = f(key)
    except Exception:
        return None
    return bool(r) or bool(f("__all__"))


def wrapped(c, n):
    """The negative indexes of an include or exclude, made positive."""
    if isinstance(c, dict):
        return {_index(k, n): x for k, x in c.items()}
    if isinstance(c, set):
        return {_index(k, n) for k in c}
    return c


def _index(k, n):
    if n is None:
        try:
            neg = bool(k < 0)
        except Exception:
            neg = False
        if neg:
            raise ValueError("Negative indices cannot be used to exclude items on unsized iterables")
        return k
    try:
        r = k.__mod__(n)
    except Exception:
        return k
    return r


class Filter:
    """The include and exclude of a schema, as hashes; they come after those of the call."""
    __slots__ = ("include", "exclude", "plain")

    def __init__(self, include=None, exclude=None):
        self.include = include
        self.exclude = exclude
        self.plain = include is None and exclude is None

    def next(self, key, include, exclude):
        """None if the item is left out, or the include and exclude of what is inside it."""
        inner = None
        named = False       # a None given for this very item still counts as naming it
        if exclude is not None:
            if isinstance(exclude, dict):
                x = _find(exclude, key)
                if x is not NOTHING:
                    if _ellipsis_like(x):
                        return None
                    inner = x
                    named = True
            else:
                c = _contains(exclude, key)
                if c is None:
                    raise TypeError("`exclude` argument must be a set or dict.")
                if c:
                    return None
        if include is not None:
            if isinstance(include, dict):
                x = _find(include, key)
                if x is not NOTHING:
                    return (None if _ellipsis_like(x) else x), inner
            else:
                c = _contains(include, key)
                if c is None:
                    raise TypeError("`include` argument must be a set or dict.")
                if c:
                    return None, inner
            if self.include is None or hash(key) not in self.include:
                return None
        if named:
            return None, inner
        if self.plain or ((self.include is None or hash(key) in self.include) and (self.exclude is None or hash(key) not in self.exclude)):
            return ALL
        return None

    def key(self, key, st):
        if self.plain and st.include is None and st.exclude is None:
            return ALL
        return self.next(key, st.include, st.exclude)

    def at(self, i, st):
        """The same for one index of something that has no length."""
        if self.plain and st.include is None and st.exclude is None:
            return ALL
        return self.next(i, wrapped(st.include, None), wrapped(st.exclude, None))

    def items(self, seq, st, n):
        """The items that are not left out, each with its include and exclude in the state."""
        return seq if self.plain and st.include is None and st.exclude is None else self._items(seq, st, n)

    def _items(self, seq, st, n):
        include, exclude = st.include, st.exclude
        i = 0
        for x in seq:
            if not i:
                inc, exc = wrapped(include, n), wrapped(exclude, n)
            r = self.next(i, inc, exc)
            i += 1
            if r is not None:
                st.include, st.exclude = r
                yield x
        st.include, st.exclude = include, exclude


def _set_or_none(v, ints):
    if v is None:
        return None
    if not isinstance(v, set):
        raise not_a(v, "set")
    if ints:
        for x in v:
            if not hasattr(type(x), "__index__"):
                raise TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer")
            if x.__index__() < 0:
                raise OverflowError("can't convert negative int to unsigned")
    return {hash(x) for x in v}


def filter_of(schema, ints):
    s = schema.get("serialization")
    return Filter(_set_or_none(s.get("include"), ints), _set_or_none(s.get("exclude"), ints)) if s else EVERYTHING


EVERYTHING = Filter()

