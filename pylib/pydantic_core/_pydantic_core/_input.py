"""What each kind of value accepts, from Python (kind 0), from JSON (1) or from text only (2)."""
import binascii
from collections import Counter, OrderedDict, deque
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from decimal import Decimal, DecimalException
from enum import EnumMeta
from fractions import Fraction
from math import isfinite

from . import _dates as D
from ._base import ArgsKwargs
from ._errors import ErrorType, ValError, bad, is_i64

PYTHON, JSON, STRINGS = 0, 1, 2
LAX, STRICT, EXACT = 0, 1, 2


class State:
    """What a validation carries along. exact: -1 = nobody asks, else the lowest of LAX, STRICT, EXACT so far."""
    __slots__ = ("kind", "input_type", "strict", "extra", "from_attributes", "context", "by_alias", "by_name", "exact", "fields_set_count", "partial",
                 "has_field_error", "field_name", "data", "self_instance", "guard", "depth", "repeated")

    def __init__(self, kind=0, strict=None, extra=None, from_attributes=None, context=None, by_alias=None, by_name=None, partial=0, field_name=None, self_instance=None):
        self.kind = self.input_type = kind
        self.strict = strict
        self.extra = extra
        self.from_attributes = from_attributes
        self.context = context
        self.by_alias = by_alias
        self.by_name = by_name
        self.exact = -1
        self.fields_set_count = None
        self.partial = partial
        self.has_field_error = False
        self.field_name = field_name
        self.data = None
        self.self_instance = self_instance
        self.guard = None
        self.depth = 0
        self.repeated = False

    def floor(self, x):
        if x < self.exact:
            self.exact = x


def as_python(validator, v, st):
    """Validates a value that is Python's whatever the input was."""
    k = st.kind
    if k == 0:
        return validator.validate(v, st)
    st.kind = 0
    try:
        return validator.validate(v, st)
    finally:
        st.kind = k


def as_key(validator, k, st):
    """Validates the key of a dict: the one of a JSON object is text, read as such even when strict."""
    if st.kind != 1:
        return validator.validate(k, st)
    st.kind = 2
    try:
        return validator.validate(k, st)
    finally:
        st.kind = 1


# --- numbers of any object ---

def as_i64(v):
    """The object as a whole number of 64 bits, None if it isn't one."""
    if type(v) is not int:
        if isinstance(v, int):
            v = int.__index__(v)
        elif hasattr(type(v), "__index__"):
            try:
                v = v.__index__()
            except Exception:
                return None
        else:
            return None
    return v if is_i64(v) else None


def as_f64(v):
    """The object as a float, None if it can't be one."""
    if isinstance(v, float):
        return v if type(v) is float else float.__float__(v)
    t = type(v)
    if hasattr(t, "__float__") or hasattr(t, "__index__"):
        try:
            return float(v)
        except Exception:
            return None
    return None


def utf8(s):
    """The plain str, if it can be written as UTF-8."""
    if not s.isascii():
        try:
            s.encode()
        except UnicodeEncodeError:
            raise bad("string_unicode", s) from None
    return s if type(s) is str else str.__str__(s)


def text_of(v, error):
    if isinstance(v, str):
        return utf8(v)
    if isinstance(v, bytes):
        try:
            return v.decode()
        except UnicodeDecodeError:
            raise bad(error, v) from None
    return None


def enum_value(v):
    """(value,) of the member of an enum whose metaclass is EnumMeta itself, else None."""
    if type(type(v)) is EnumMeta:
        try:
            return (v.value,)
        except AttributeError:
            pass
    return None


# --- str, bytes, bool ---

def v_str(v, strict, st, coerce=False):
    if type(v) is str:
        if st.kind and st.exact > STRICT:
            st.exact = STRICT
        return v
    if st.kind:
        if st.kind == 1 and coerce and not strict and type(v) in (int, float):
            st.floor(LAX)
            return str(v) if type(v) is int else float_text(v)
        if isinstance(v, str):
            st.floor(STRICT)
            return str.__str__(v)
        raise bad("string_type", v)
    if isinstance(v, str):
        r = utf8(v)
        st.floor(STRICT)
        return r
    if not strict:
        if isinstance(v, (bytes, bytearray)):
            try:
                r = v.decode("utf-8")
            except UnicodeDecodeError:
                raise bad("string_unicode", v) from None
        elif coerce and type(v) is not bool and isinstance(v, (int, float, Decimal)):
            r = str(v)
        else:
            e = enum_value(v)
            if e is None:
                raise bad("string_type", v)
            r = str(e[0])
        st.floor(LAX)
        return r
    raise bad("string_type", v)


def float_text(x):
    """A float as Rust shows it: no exponent, and no .0 for whole numbers."""
    if x != x:
        return "NaN"
    if not isfinite(x):
        return "inf" if x > 0 else "-inf"
    s = repr(x)
    if "e" in s:
        s = format(Decimal(s), "f")
    return s[:-2] if s.endswith(".0") else s


def b64(s):
    std = False
    while True:
        try:
            return _b64(s, b"+/" if std else b"-_")
        except _B64Error as e:
            if not std and e.byte in (43, 47):
                std = True
                continue
            raise ValueError(str(e)) from None


class _B64Error(Exception):
    byte = None


def _b64_byte(c, i):
    e = _B64Error(f"Invalid symbol {c}, offset {i}.")
    e.byte = c
    return e


def _b64(s, more):
    n = len(s)
    ok = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789" + more
    core = s.rstrip(b"=")
    tail = (n - 1) // 4 * 4 if n else 0
    if core.translate(None, ok):
        for i, c in enumerate(core):
            if c not in ok:
                if c == 61 and i >= tail:
                    i = i if i - tail < 2 else tail + s[tail:].index(b"=")
                raise _b64_byte(c, i)
    k = len(core)
    if k < tail:
        raise _b64_byte(61, k)
    if n and k - tail < 2:
        if k < n:
            raise _b64_byte(61, k)
        raise _B64Error(f"Invalid input length: {k}")
    left = k - tail
    if left == 2 and ok.index(core[-1]) & 15 or left == 3 and ok.index(core[-1]) & 3:
        raise _B64Error(f"Invalid last symbol {core[-1]}, offset {k - 1}.")
    if more != b"+/":
        core = core.replace(b"-", b"+").replace(b"_", b"/")
    return binascii.a2b_base64(core + b"=" * (-k % 4))


def unhex(s):
    if len(s) % 2:
        raise ValueError("Odd number of digits")
    try:
        if s.isalnum():
            return binascii.unhexlify(s)
    except binascii.Error:
        pass
    for i, c in enumerate(s):
        if c not in b"0123456789abcdefABCDEF":
            c = {39: "\\'", 92: "\\\\", 10: "\\n", 13: "\\r", 9: "\\t", 0: "\\0"}.get(c) or (chr(c) if 32 <= c < 127 or c > 160 and c != 173 else f"\\u{{{c:x}}}")
            raise ValueError(f"Invalid character '{c}' at position {i}")
    return b""


def text_bytes(s, mode, v):
    b = s.encode()
    if mode == "utf8":
        return b
    try:
        return b64(b) if mode == "base64" else unhex(b)
    except ValueError as e:
        raise bad("bytes_invalid_encoding", v, {"encoding": mode, "encoding_error": str(e)}) from None


def v_bytes(v, strict, st, mode="utf8"):
    if st.kind:
        if isinstance(v, str):
            r = text_bytes(utf8(v), mode, v)
            st.floor(STRICT)
            return r
        raise bad("bytes_type", v)
    if isinstance(v, bytes):
        st.floor(EXACT if type(v) is bytes else STRICT)
        return v
    if not strict:
        if isinstance(v, str):
            r = text_bytes(utf8(v), mode, v)
        elif isinstance(v, bytearray):
            r = bytes(v)
        else:
            raise bad("bytes_type", v)
        st.floor(LAX)
        return r
    raise bad("bytes_type", v)


_bools = {"0": False, "f": False, "n": False, "no": False, "off": False, "false": False, "1": True, "t": True, "y": True, "on": True, "yes": True, "true": True}


def str_bool(s, v):
    r = _bools.get(s.lower()) if s.isascii() else None
    if r is None:
        raise bad("bool_parsing", v)
    return r


def v_bool(v, strict, st):
    k = st.kind
    if k == 2:
        if isinstance(v, str):
            r = str_bool(utf8(v), v)
            st.floor(STRICT)
            return r
        raise bad("bool_type", v)
    if type(v) is bool:
        st.floor(EXACT)
        return v
    if not strict:
        s = text_of(v, "bool_parsing")
        if s is not None:
            r = str_bool(s, v)
            st.floor(LAX)
            return r
        n = as_i64(v)
        if n is None:
            f = as_f64(v) if k == 0 or type(v) is float else None
            if f is None or not isfinite(f) or f % 1.0 != 0.0 or not -9.223372036854775808e18 < f < 9.223372036854775807e18:
                raise bad("bool_type", v)
            n = int(f)
        if n != 0 and n != 1:
            raise bad("bool_parsing", v)
        st.floor(LAX)
        return n == 1
    raise bad("bool_type", v)


# --- int, float ---

def float_int(f, v):
    if not isfinite(f):
        raise bad("finite_number", v)
    if f % 1.0 != 0.0:
        raise bad("int_from_float", v)
    if -9.223372036854775808e18 < f < 9.223372036854775807e18:
        return int(f)
    raise bad("int_parsing_size", v)


def _json_int(s):
    """The int that JSON would read in s, None if it wouldn't."""
    d = s[1:] if s[:1] == "-" else s
    if not d.isascii() or not d.isdigit() or d[0] == "0" and len(d) > 1:
        return None
    if len(d) > 4300:
        raise OverflowError
    return int(s)


def _no_underscores(s):
    if s[:1] == "_" or s[-1:] == "_" or "_" not in s or "__" in s:
        return None
    return s.replace("_", "")


RUST_SPACE = "\t\n\x0b\x0c\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"


def _clean_int(s):
    n = len(s.encode())
    s = s.strip(RUST_SPACE)
    if s[:1] == "+":
        s = s[1:]
        if s[:1] == "-":
            return None
    sign = ""
    if s[:1] == "-":
        s = s[1:]
        if s[:1] in ("-", "+") and s:
            return None
        sign = "-"
    c = s[:1]
    if c == "0":
        for i, c in enumerate(s):
            if c in "0_":
                continue
            if c in "123456789-":
                s = s[i:]
            elif c == ".":
                s = s[i - 1:]
            else:
                return None
            break
        else:
            s = s[-1]
    elif not c or c not in "123456789-":
        return None
    whole, dot, rest = s.partition(".")
    if dot and rest and not rest.strip("0"):
        s = whole
    r = _no_underscores(s)
    if r is not None:
        return sign + r
    return None if n == len(s.encode()) else sign + s


def str_int(s, v):
    try:
        r = _json_int(s)
    except OverflowError:
        raise bad("int_parsing_size", v) from None
    if r is None:
        c = _clean_int(s)
        if c is not None:
            try:
                r = _json_int(c)
            except OverflowError:
                pass
        if r is None:
            raise bad("int_parsing", v)
    return r


def ratio_int(x, v):
    n, d = x.as_integer_ratio()
    if d != 1:
        raise bad("int_from_float", v)
    return n


def v_int(v, strict, st):
    k = st.kind
    if type(v) is int and k != 2:
        return v                                   # EXACT is the highest: no floor to lower
    if k == 2:
        if isinstance(v, str):
            r = str_int(utf8(v), v)
            st.floor(STRICT)
            return r
        raise bad("int_type", v)
    if isinstance(v, int):
        if type(v) is bool:
            if strict:
                raise bad("int_type", v)
            st.floor(LAX)
        else:
            st.floor(STRICT)
        return int.__index__(v)
    if not strict:
        s = text_of(v, "int_parsing")
        if s is not None:
            r = str_int(s, v)
        elif type(v) is float:
            r = float_int(v, v)
        elif k:
            raise bad("int_type", v)
        elif isinstance(v, Decimal):
            if not v.is_finite():
                raise bad("finite_number", v)
            r = ratio_int(v, v)
        elif isinstance(v, Fraction):
            r = ratio_int(v, v)
        else:
            f = as_f64(v)
            if f is not None:
                r = float_int(f, v)
            else:
                e = enum_value(v)
                if e is None:
                    raise bad("int_type", v)
                r = e[0]
        st.floor(LAX)
        return r
    raise bad("int_type", v)


_float_names = {"inf", "infinity", "nan"}


def _rust_parse(s):
    """str.parse::<f64>()."""
    if not s.isascii() or "_" in s or not s or s[0] in RUST_SPACE or s[-1] in RUST_SPACE:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def str_float(s, v):
    r = _rust_parse(s.strip(RUST_SPACE))
    if r is None:
        c = _no_underscores(s)
        r = None if c is None else _rust_parse(c)
        if r is None:
            raise bad("float_parsing", v)
    return r


def v_float(v, strict, st):
    k = st.kind
    if type(v) is float:
        return v
    if k == 2:
        if isinstance(v, str):
            r = str_float(utf8(v), v)
            st.floor(STRICT)
            return r
        raise bad("float_type", v)
    if not strict:
        s = text_of(v, "float_parsing")
        if s is not None:
            r = str_float(s, v)
            st.floor(LAX)
            return r
    if type(v) is bool:
        if strict:
            raise bad("float_type", v)
        st.floor(LAX)
        return 1.0 if v else 0.0
    if k and type(v) is not int:
        raise bad("float_type", v)
    r = as_f64(v)
    if r is None:
        if not k:
            raise bad("float_type", v)
        r = float("inf") if v > 0 else float("-inf")
    st.floor(STRICT)
    return r


# --- Decimal, Fraction, complex ---

def make_decimal(x, v):
    try:
        return Decimal(x)
    except DecimalException:
        raise bad("decimal_parsing", v) from None
    except (TypeError, ValueError, OverflowError):
        raise bad("decimal_type", v) from None


def v_decimal(v, strict, st):
    k = st.kind
    if k == 0:
        if type(v) is Decimal:
            st.floor(EXACT)
            return v
        if not strict:
            r = None
            if isinstance(v, str) or isinstance(v, int) and type(v) is not bool:
                r = make_decimal(v, v)
            elif isinstance(v, float):
                r = make_decimal(str(v), v)
            elif type(v) is tuple and len(v) == 3:
                try:
                    r = make_decimal(v, v)
                except ValError:
                    pass
            if r is not None:
                st.floor(LAX)
                return r
        if isinstance(v, Decimal):
            r = make_decimal(v, v)
            st.floor(STRICT)
            return r
        raise bad("is_instance_of", v, {"class": "Decimal"}) if strict else bad("decimal_type", v)
    if type(v) is float:
        r = make_decimal(float_text(v), v)
    elif isinstance(v, str) or type(v) is int:
        r = make_decimal(v, v)
    elif k == 1 and type(v) is list and len(v) == 3 and not strict:
        try:
            r = make_decimal(v, v)
        except ValError:
            raise bad("decimal_type", v) from None
        st.floor(LAX)
        return r
    else:
        raise bad("decimal_type", v)
    st.floor(STRICT)
    return r


def make_fraction(x, v):
    if isinstance(x, str):
        p = max(x.rfind("e"), x.rfind("E"))
        if p >= 0:
            try:
                n = int(x[p + 1:].strip())
            except ValueError:
                n = 0
            if abs(n) > 4300:
                raise bad("fraction_parsing", v)
    try:
        return Fraction(x)
    except TypeError:
        raise bad("fraction_type", v) from None
    except (ValueError, ZeroDivisionError, OverflowError):
        raise bad("fraction_parsing", v) from None


def v_fraction(v, strict, st):
    if st.kind == 0:
        if isinstance(v, Fraction):
            st.floor(EXACT if type(v) is Fraction else STRICT)
            return v
        if strict:
            raise bad("is_instance_of", v, {"class": "Fraction"})
        r = make_fraction(v, v)
        st.floor(LAX)
        return r
    if type(v) is float:
        r = make_fraction(float_text(v), v)
    elif isinstance(v, str) or type(v) is int:
        r = make_fraction(v, v)
    else:
        raise bad("fraction_type", v)
    st.floor(STRICT)
    return r


def _str_complex(s, v):
    try:
        return complex(s)
    except ValueError:
        raise bad("complex_str_parsing", v) from None


def v_complex(v, strict, st):
    k = st.kind
    if k == 0:
        if isinstance(v, complex):
            st.floor(STRICT)
            return v
        if strict:
            raise bad("is_instance_of", v, {"class": "complex"})
        try:
            r = complex(v)
        except Exception:
            raise bad("complex_type", v) from None
        st.floor(LAX)
        return r
    if isinstance(v, str):
        r = _str_complex(v, v)
        st.floor(STRICT)
        return r
    if type(v) is float or type(v) is int and is_i64(v):
        if strict:
            raise bad("complex_str_parsing", v)
        st.floor(LAX)
        return complex(float(v), 0.0)
    raise bad("complex_type", v)


# --- dates ---

def _raw_text(v, st):
    """The bytes of text to read as a date, None if v isn't text."""
    if isinstance(v, str):
        return utf8(v).encode()
    if st.kind == 0 and isinstance(v, bytes):
        return bytes(v)
    return None


def _done(st):
    st.floor(LAX if st.kind == 0 else STRICT)


def v_date(v, strict, st, unit):
    if st.kind == 0:
        if type(v) is date:
            st.floor(EXACT)
            return v
        if isinstance(v, datetime):
            raise bad("date_type", v)
        if isinstance(v, date):
            st.floor(STRICT)
            return v
        if strict:
            raise bad("date_type", v)
    b = _raw_text(v, st)
    if b is None:
        raise bad("date_type", v)
    try:
        r = D.parse_date(b, unit)
    except D.ParseError as e:
        raise bad("date_parsing", v, {"error": str(e)}) from None
    _done(st)
    return r


def _number(v, st):
    """int of 64 bits or float of a value that isn't text, None without one."""
    if type(v) is bool:
        return None
    n = as_i64(v)
    if n is not None:
        return n
    if st.kind and type(v) is not float:
        return None
    return as_f64(v)


def v_time(v, strict, st, cut):
    if st.kind == 0:
        if isinstance(v, time):
            st.floor(EXACT if type(v) is time else STRICT)
            return v
        if strict:
            raise bad("time_type", v)
    b = _raw_text(v, st)
    try:
        if b is not None:
            r = D.parse_time(b, cut)
            _done(st)
            return r
        n = None if strict else _number(v, st)
        if n is None:
            if st.kind == 1 and not strict and type(v) is int:
                raise D.ParseError(D.TIME_LARGE)
            raise bad("time_type", v)
        r = D.time_from(n, 0) if type(n) is int else D.time_from_float(n)
    except D.ParseError as e:
        raise bad("time_parsing", v, {"error": str(e)}) from None
    st.floor(LAX)
    return r


def v_datetime(v, strict, st, cut, unit):
    if st.kind == 0:
        if isinstance(v, datetime):
            st.floor(EXACT if type(v) is datetime else STRICT)
            return v
        if strict:
            raise bad("datetime_type", v)
    b = _raw_text(v, st)
    try:
        if b is not None:
            r = D.parse_datetime(b, cut, unit)
            _done(st)
            return r
        n = None if strict else _number(v, st)
        if n is None:
            if st.kind or not isinstance(v, date):
                raise bad("datetime_type", v)
            r = datetime(v.year, v.month, v.day)
        else:
            r = D.datetime_from(n, 0, unit) if type(n) is int else D.datetime_from_float(n, unit)
    except D.ParseError as e:
        raise bad("datetime_parsing", v, {"error": str(e)}) from None
    st.floor(LAX)
    return r


def v_timedelta(v, strict, st, cut):
    if st.kind == 0:
        if isinstance(v, timedelta):
            st.floor(EXACT if type(v) is timedelta else STRICT)
            return v
        if strict:
            raise bad("time_delta_type", v)
    b = _raw_text(v, st)
    try:
        if b is not None:
            r = D.parse_duration(b, cut)
            _done(st)
            return r
        n = None if strict else (as_i64(v) if st.kind == 0 and type(v) is bool else _number(v, st))
        if n is None:
            raise bad("time_delta_type", v)
        r = D.duration_from(n) if type(n) is int else D.duration_from_float(n)
    except D.ParseError as e:
        raise bad("time_delta_parsing", v, {"error": str(e)}) from None
    st.floor(LAX)
    return r


# --- containers: they give back the object to walk ---

def _sequence(v):
    """The iterable to walk for a value that isn't exactly the wanted kind, None if it isn't one."""
    if isinstance(v, (list, tuple, set, frozenset)):
        return v
    if isinstance(v, (str, bytes, bytearray, dict, Mapping)):
        return None
    try:
        return iter(v)
    except Exception:
        return None


def _seq(v, strict, st, cls, error):
    if st.kind == 0:
        if isinstance(v, cls):
            st.floor(EXACT)
            return v
        if not strict:
            r = _sequence(v)
            if r is not None:
                st.floor(LAX)
                return r
    elif st.kind == 1 and type(v) is list:
        st.floor(EXACT if cls is list else STRICT)
        return v
    raise bad(error, v)


def v_list(v, strict, st):
    return _seq(v, strict, st, list, "list_type")


def v_tuple(v, strict, st):
    return _seq(v, strict, st, tuple, "tuple_type")


def v_set(v, strict, st):
    return _seq(v, strict, st, set, "set_type")


def v_frozenset(v, strict, st):
    return _seq(v, strict, st, frozenset, "frozen_set_type")


def v_deque(v, strict, st):
    return _seq(v, strict, st, deque, "deque_type")


def length_of(s):
    """len() as the errors give it, None for iterators."""
    try:
        return len(s)
    except Exception:
        return None


def v_dict(v, strict, st):
    if type(v) is dict or isinstance(v, dict) or st.kind == 0 and not strict and isinstance(v, Mapping):
        return v
    raise bad("dict_type", v)


def _dict_like(v, strict, st, cls, error):
    if st.kind:
        if isinstance(v, dict):
            st.floor(STRICT)
            return v
    elif isinstance(v, cls):
        st.floor(EXACT)
        return v
    elif not strict and isinstance(v, Mapping):
        st.floor(LAX)
        return v
    raise bad(error, v)


def v_ordered_dict(v, strict, st):
    return _dict_like(v, strict, st, OrderedDict, "ordered_dict_type")


def v_counter(v, strict, st):
    return _dict_like(v, strict, st, Counter, "counter_type")


def string_value(v):
    """A value of the kind "strings": text or a dict."""
    if isinstance(v, (str, dict)):
        return v
    raise bad("string_type", v)


def pairs(d, st):
    """The (key, value) of a mapping that v_dict let through."""
    if st.kind == 1:
        return d.pairs if st.repeated and hasattr(d, "pairs") else d.items()
    if st.kind == 2:
        return _string_pairs(d)
    return d.items() if type(d) is dict or type(d) is Counter else _mapping_pairs(d)


def _string_pairs(d):
    for k, v in d.items():
        if not isinstance(k, str):
            raise bad("string_type", k)
        yield k, string_value(v)


def _mapping_pairs(d):
    try:
        r = list(d.items())
    except Exception as e:
        raise bad("mapping_type", d, {"error": err_text(e)}) from None
    for x in r:
        if not isinstance(x, tuple) or len(x) != 2:
            raise bad("mapping_type", d, {"error": "Mapping items must be tuples of (key, value) pairs"})
        yield x


def err_text(e):
    """Type: message, as the errors carry it."""
    try:
        s = str(e)
        return f"{type(e).__qualname__}: {s}" if s else type(e).__qualname__
    except Exception:
        return f"{type(e).__qualname__}: <exception str() failed>"


def applicable(v):
    """True if the attributes of the object may be the fields."""
    m = getattr(type(v), "__module__", None)
    return isinstance(m, str) and m not in ("builtins", "datetime", "collections")


def v_args(v, st):
    """(args or None, kwargs or None) of a call."""
    if isinstance(v, dict) and st.kind != 2:
        return None, v
    if st.kind == 0:
        if isinstance(v, ArgsKwargs):
            return v.args, v.kwargs
        if isinstance(v, (tuple, list)):
            return tuple(v), None
    elif st.kind == 1 and type(v) is list:
        return v, None
    raise bad("arguments_type", v)


def v_dataclass_args(v, st, name):
    if isinstance(v, dict):
        return None, v
    if st.kind == 0 and isinstance(v, ArgsKwargs):
        return v.args, v.kwargs
    if st.kind == 2:
        raise bad("arguments_type", v)
    raise bad("dataclass_type", v, {"class_name": name})
