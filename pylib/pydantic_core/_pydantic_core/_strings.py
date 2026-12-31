"""str, Decimal, literals, enums, UUID, generators, MISSING."""
import re
import uuid
from decimal import Decimal, DecimalException

from ._base import PydanticUndefined
from ._build import class_repr, is_strict, need, option
from ._errors import Omit, SchemaError, UseDefault, ValError, bad, omit_error, use_default_error, validation_error
from ._input import LAX, RUST_SPACE, State, is_i64, string_value, v_bool, v_bytes, v_decimal, v_float, v_int, v_str, utf8
from ._json import plain
from ._regex import compiled
from ._simple import LIMITS, AnyValidator, Validator, _limit, _Strict, limit_error


class StrValidator(Validator):
    __slots__ = ("strict", "coerce")
    kind = "str"
    plain = 16

    def __init__(self, strict, coerce):
        self.strict = strict
        self.coerce = coerce

    def validate(self, v, st):
        if type(v) is str and st.kind == 0:
            return v
        return v_str(v, self.strict if st.strict is None else st.strict, st, self.coerce)


def _pattern(p, engine):
    if isinstance(p, re.Pattern):
        if not isinstance(p.pattern, str):
            raise SchemaError(f"Invalid pattern, must be str or re.Pattern: {p}")
        return p.pattern, p
    if not isinstance(p, str):
        raise SchemaError(f"Invalid pattern, must be str or re.Pattern: {p}")
    if engine is None or engine == "rust-regex":
        return p, compiled(p)
    if engine == "python-re":
        return p, re.compile(p)
    raise SchemaError(f"Invalid regex engine: {engine}")


class ConstrainedStr(StrValidator):
    __slots__ = ("pattern", "regex", "low", "high", "strip", "lower", "upper", "ascii")
    kind = "constrained-str"
    plain = 0

    def validate(self, v, st):
        s = v_str(v, self.strict if st.strict is None else st.strict, st, self.coerce)
        if not s.isascii():
            utf8(s)
        if self.strip:
            s = s.strip(RUST_SPACE)
        if self.ascii and not s.isascii():
            raise bad("string_not_ascii", v)
        if self.low is not None and len(s) < self.low:
            raise bad("string_too_short", v, {"min_length": self.low})
        if self.high is not None and len(s) > self.high:
            raise bad("string_too_long", v, {"max_length": self.high})
        if self.regex is not None and self.regex.search(s) is None:
            raise bad("string_pattern_mismatch", v, {"pattern": self.pattern})
        if self.lower:
            return s.lower()
        return s.upper() if self.upper else s


def make_str(schema, config, defs):
    p = schema.get("pattern")
    if p is not None:
        p = _pattern(p, option(schema, config, "regex_engine"))
    low = option(schema, config, "min_length", "str_min_length")
    high = option(schema, config, "max_length", "str_max_length")
    strip, lower, upper = (bool(option(schema, config, k, "str_" + k)) for k in ("strip_whitespace", "to_lower", "to_upper"))
    ascii_only = bool(option(schema, config, "ascii_only"))
    a = is_strict(schema, config), bool(option(schema, config, "coerce_numbers_to_str"))
    if p is None and low is None and high is None and not (strip or lower or upper or ascii_only):
        return StrValidator(*a)
    r = ConstrainedStr(*a)
    r.pattern, r.regex = p or (None, None)
    r.low, r.high, r.strip, r.lower, r.upper, r.ascii = low, high, strip, lower, upper, ascii_only
    return r


# --- Decimal ---

BIG = (1 << 64) - 1


def _digits(n, e):
    """(decimals, digits) of n digits with that exponent."""
    return (0, min(n + e, BIG)) if e >= 0 else (-e, max(n, -e))


class DecimalValidator(_Strict):
    __slots__ = LIMITS + ("allow", "places", "digits")
    kind = "decimal"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        self.allow = bool(option(schema, config, "allow_inf_nan"))
        self.places = schema.get("decimal_places")
        self.digits = schema.get("max_digits")
        if self.allow and (self.places is not None or self.digits is not None):
            raise ValueError("allow_inf_nan=True cannot be used with max_digits or decimal_places")
        py = State()
        for k in LIMITS:
            setattr(self, k, _limit(schema, k, lambda x: v_decimal(x, False, py), "a Decimal instance"))
        m = self.multiple_of
        if m is not None and not (m.is_finite() and m > 0):
            raise ValueError("'multiple_of' must be a finite number greater than 0")

    def validate(self, v, st):
        d = v_decimal(v, self.strict if st.strict is None else st.strict, st)
        if not self.allow:
            if not d.is_finite():
                raise bad("finite_number", v)
            if self.places is not None or self.digits is not None:
                self.count(d, v)
        m = self.multiple_of
        if m is not None:
            try:
                ok = d / m % 1 == 0
            except DecimalException:
                ok = False
            if not ok:
                raise limit_error("multiple_of", "multiple_of", m, v)
        for name, key, c in (("less_than_equal", "le", self.le), ("less_than", "lt", self.lt), ("greater_than_equal", "ge", self.ge), ("greater_than", "gt", self.gt)):
            if c is not None and (d.is_nan() or not (d <= c if key == "le" else d < c if key == "lt" else d >= c if key == "ge" else d > c)):
                raise limit_error(name, key, c, v)
        return d

    def count(self, d, v):
        _, digits, e = d.as_tuple()
        n = len(digits)
        zeros = 0
        for x in reversed(digits):
            if x:
                break
            zeros += 1
        a = _digits(n, e)
        b = (0, 1) if zeros == n else a if e >= 0 else _digits(n - zeros, e + zeros)
        most, places = self.digits, self.places
        if most is not None and a[1] > most and b[1] > most:
            raise bad("decimal_max_digits", v, {"max_digits": most})
        if places is not None:
            if a[0] > places and b[0] > places:
                raise bad("decimal_max_places", v, {"decimal_places": places})
            if most is not None:
                whole = max(most - places, 0)
                if max(a[1] - a[0], 0) > whole and max(b[1] - b[0], 0) > whole:
                    raise bad("decimal_whole_digits", v, {"whole_digits": whole})


# --- literals and enums ---

_quiet = State()


class Lookup:
    """Which of the expected values an input is."""
    __slots__ = ("bools", "ints", "strs", "hashed", "others", "primitives")

    def __init__(self, expected):
        self.bools, self.ints, self.strs, self.hashed, self.others, self.primitives = {}, {}, {}, {}, [], {}
        for k, r in expected:
            r = (r,)
            if type(k) is bool:
                self.bools[k] = r
                self.primitives[k] = r
            if type(k) is int:
                if is_i64(k):
                    self.ints[k] = r
                    self.primitives[k] = r
                else:
                    self.hashed[k] = r
            elif type(k) is str:
                try:
                    k.encode()
                except UnicodeEncodeError:
                    raise SchemaError(f"error extracting str {k!r}") from None
                self.strs[k] = r
                self.primitives[k] = r
            else:
                try:
                    self.hashed[k] = r
                except Exception:
                    self.others.append((k, r))

    def find(self, v, st):
        """(value,) or None."""
        k = st.kind
        if self.bools:
            b = v if type(v) is bool else None
            if k == 2:
                b = self.quiet(v_bool, v, True, 2)
            if b is not None:
                r = self.bools.get(b)
                if r is not None:
                    return r
        if self.ints and k != 2 and type(v) is int:
            if not is_i64(v):
                raise bad("int_parsing_size", v)
            r = self.ints.get(v)
            if r is not None:
                return r
        if self.strs and type(v) is str:
            r = self.strs.get(v if k else utf8(v))
            if r is not None:
                return r
        if self.hashed:
            try:
                r = self.hashed.get(v)
            except Exception:
                r = None
            if r is not None:
                return r
        for x, r in self.others:
            try:
                if x == v:
                    return r
            except Exception:
                pass
        if self.primitives:
            try:
                return self.primitives.get(v)
            except Exception:
                pass
        return None

    def quiet(self, read, v, strict, kind):
        _quiet.kind = kind
        try:
            return read(v, strict, _quiet)
        except ValError:
            return None

    def as_int(self, v, strict, st):
        if self.ints:
            n = self.quiet(v_int, v, strict, st.kind)
            if n is not None:
                if not is_i64(n):
                    raise bad("int_parsing_size", n)
                return self.ints.get(n)
        return None

    def as_str(self, v, strict, st):
        if self.strs:
            s = self.quiet(v_str, v, strict, st.kind)
            if s is not None:
                return self.strs.get(s)
        return None

    def as_float(self, v, strict, st):
        if self.hashed:
            x = self.quiet(v_float, v, strict, st.kind)
            if x is not None:
                return self.hashed.get(x)
        return None


def one_of(reprs):
    return reprs[0] if len(reprs) == 1 else ", ".join(reprs[:-1]) + " or " + reprs[-1]


class LiteralValidator(Validator):
    __slots__ = ("lookup", "expected", "name")

    def __init__(self, schema, config, defs=None):
        e = need(schema, "expected")
        if not e:
            raise SchemaError("`expected` should have length > 0")
        r = [repr(x) for x in e]
        self.expected = one_of(r)
        self.name = f"literal[{','.join(r)}]"
        self.lookup = Lookup((x, x) for x in e)

    def get_name(self):
        return self.name

    def validate(self, v, st):
        r = self.lookup.find(v, st)
        if r is None:
            raise bad("literal_error", v, {"expected": self.expected})
        return r[0]


class EnumValidator(_Strict):
    __slots__ = ("cls", "lookup", "expected", "text", "name", "sub")

    def __init__(self, schema, config, defs=None):
        m = need(schema, "members")
        if not m:
            raise SchemaError("`members` should have length > 0")
        e = [(x.value, x) for x in m]
        self.expected = one_of([repr(k) for k, _ in e])
        self.cls = need(schema, "cls")
        self.text = class_repr(schema, self.cls)
        self.lookup = Lookup(e)
        self.sub = schema.get("sub_type")
        if self.sub not in ("int", "str", "float", None):
            raise SchemaError("`sub_type` must be one of: 'int', 'str', 'float' or None")
        _Strict.__init__(self, schema, config)
        self.name = f"{self.sub + '-' if self.sub else ''}enum[{self.text}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        if st.kind == 0 and type(v) is self.cls:
            return v
        strict = self.strict if st.strict is None else st.strict
        if strict and st.input_type == 0:
            raise bad("is_instance_of", v, {"class": self.text})
        st.floor(LAX)
        k, sub = self.lookup, self.sub
        if sub == "int":
            r = k.as_int(v, strict, st)
        elif sub == "str":
            r = k.as_str(v, strict, st)
        elif sub == "float":
            r = k.as_float(v, strict, st)
        else:
            r = k.find(v, st)
            if r is None and not strict and st.kind == 0:
                if isinstance(v, str):
                    r = k.as_str(v, False, st)
                elif isinstance(v, (int, float)):
                    r = k.as_int(v, False, st)
        if r is not None:
            return r[0]
        try:
            return self.cls(plain(v))
        except ValueError:
            raise bad("enum", v, {"expected": self.expected}) from None


# --- UUID ---

_hex32 = re.compile("[0-9a-fA-F]{32}").fullmatch
_hex36 = re.compile("[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}").fullmatch


def parse_uuid(s):
    if len(s) == 32 and _hex32(s) or len(s) == 36 and _hex36(s):
        return int(s.replace("-", ""), 16)
    t, off, simple = s, 0, True
    if len(s) > 1 and s[0] == "{" and s[-1] == "}":
        t, off, simple = s[1:-1], 1, False
    elif s.startswith("urn:uuid:"):
        t, off, simple = s[9:], 9, False
    if not simple and _hex36(t):
        return int(t.replace("-", ""), 16)
    at = off
    dashes = []
    for c in t:
        if c == "-":
            dashes.append(at - off)
        elif c not in "0123456789abcdefABCDEF":
            raise ValueError(f"invalid character: found `{c}` at {at}")
        at += len(c.encode())
    if not dashes and simple:
        raise ValueError(f"invalid length: found {len(s)}")
    if len(dashes) != 4:
        raise ValueError(f"invalid group count: expected 5, found {len(dashes) + 1}")
    starts = (0, 9, 14, 19, 24)
    for i in range(4):
        if dashes[i] != starts[i + 1] - 1:
            raise ValueError(f"invalid group length in group {i}: expected {(8, 4, 4, 4)[i]}, found {dashes[i] - starts[i]}")
    raise ValueError(f"invalid group length in group 4: expected 12, found {len(s) - 24}")


class UuidValidator(_Strict):
    __slots__ = ("version",)
    kind = "uuid"

    def __init__(self, schema, config, defs=None):
        _Strict.__init__(self, schema, config)
        self.version = schema.get("version")

    def wrong(self, v):
        return bad("uuid_version", v, {"expected_version": self.version})

    def validate(self, v, st):
        want = self.version
        if st.kind == 0 and isinstance(v, uuid.UUID):
            if want is not None and v.version != want:
                raise self.wrong(v)
            return v
        if (self.strict if st.strict is None else st.strict) and st.input_type == 0:
            raise bad("is_instance_of", v, {"class": "UUID"})
        if st.input_type == 0:
            st.floor(LAX)
        n = self.read(v, st)
        if want is not None and (n >> 76 & 15 != want or n >> 62 & 3 != 2):
            raise self.wrong(v)
        return uuid.UUID(int=n)

    def read(self, v, st):
        try:
            if isinstance(v, str):
                return parse_uuid(utf8(v))
            if st.kind or not isinstance(v, bytes):
                raise bad("uuid_type", v)
            try:
                return parse_uuid(v.decode())
            except ValueError:
                if len(v) != 16:
                    raise ValueError(f"invalid length: expected 16 bytes, found {len(v)}") from None
                return int.from_bytes(v, "big")
        except ValueError as e:
            raise bad("uuid_parsing", v, {"error": str(e)}) from None


# --- generators ---

class InternalValidator:
    """A validator called later, by the user or by an iterator, with the state of the moment it was made."""
    __slots__ = ("name", "validator", "st", "hide", "cause", "kind")

    def __init__(self, name, validator, st, hide, cause, kind=0):
        self.name = name
        self.validator = validator
        self.hide = hide
        self.cause = cause
        s = self.st = State(kind, st.strict, st.extra, st.from_attributes, st.context, st.by_alias, st.by_name, 0, st.field_name, st.self_instance)
        s.input_type = st.input_type
        s.data = st.data
        s.exact = st.exact
        s.fields_set_count = st.fields_set_count
        s.guard = None if st.guard is None else set(st.guard)
        s.depth = st.depth
        s.repeated = st.repeated

    def failed(self, e, loc):
        if loc is not None:
            e.outer(loc)
        return validation_error(self.name, e.lines, 0, self.hide, self.cause)

    def validate(self, v, loc=None):
        self.st.has_field_error = False
        try:
            return self.validator.validate(v, self.st)
        except ValError as e:
            raise self.failed(e, loc) from None
        except Omit:
            raise omit_error() from None
        except UseDefault:
            raise use_default_error() from None

    def validate_assignment(self, obj, name, value, loc=None):
        s = self.st
        old = s.field_name
        s.field_name = name
        s.has_field_error = False
        try:
            return self.validator.validate_assignment(obj, name, value, s)
        except ValError as e:
            raise self.failed(e, loc) from None
        except Omit:
            raise omit_error() from None
        except UseDefault:
            raise use_default_error() from None
        finally:
            s.field_name = old


class GeneratorValidator(Validator):
    __slots__ = ("item", "low", "high", "hide", "cause", "name")

    def __init__(self, schema, config, defs, build):
        s = schema.get("items_schema")
        x = None if s is None else build(s, config, defs)
        self.item = None if type(x) is AnyValidator else x
        self.name = f"generator[{'any' if self.item is None else self.item.get_name()}]"
        self.low = schema.get("min_length")
        self.high = schema.get("max_length")
        config = config or {}
        self.hide = bool(config.get("hide_input_in_errors"))
        self.cause = bool(config.get("validation_error_cause"))

    def get_name(self):
        return self.name

    def validate(self, v, st):
        st.partial = 0
        if st.kind and not (st.kind == 1 and isinstance(v, (list, str, dict)) or isinstance(v, str)):
            raise bad("iterable_type", v)
        try:
            it = iter(v)
        except Exception:
            raise bad("iterable_type", v) from None
        return ValidatorIterator(self, v, it, None if self.item is None else InternalValidator("ValidatorIterator", self.item, st, self.hide, self.cause, st.kind))


class ValidatorIterator:
    __slots__ = ("_g", "_input", "_it", "_v", "index")

    def __init__(self, g, input, it, v):
        self._g = g
        self._input = input
        self._it = it
        self._v = v
        self.index = 0

    def __iter__(self):
        return self

    def __next__(self):
        g = self._g
        try:
            x = next(self._it)
        except StopIteration:
            if g.low is not None and self.index < g.low:
                raise self._failed("too_short", {"field_type": "Generator", "min_length": g.low, "actual_length": self.index}) from None
            raise
        i = self.index
        self.index = i + 1
        if g.high is not None and i >= g.high:
            raise self._failed("too_long", {"field_type": "Generator", "max_length": g.high, "actual_length": None})
        return x if self._v is None else self._v.validate(x, i)

    def _failed(self, name, values):
        return validation_error("ValidatorIterator", bad(name, self._input, values).lines, 0, self._g.hide, self._g.cause)

    def __repr__(self):
        return f"ValidatorIterator(index={self.index}, schema={'None' if self._v is None else 'Some(' + self._v.validator.get_name() + ')'})"


ValidatorIterator.__module__ = "pydantic_core._pydantic_core"


# --- MISSING ---

class MissingValidator(Validator):
    __slots__ = ("inner", "name")

    def __init__(self, schema, config, defs, build):
        s = schema.get("schema")
        self.inner = None if s is None else build(s, config, defs)
        self.name = "missing-sentinel" if s is None else f"missing-sentinel[{self.inner.get_name()}]"

    def get_name(self):
        return self.name

    def validate(self, v, st):
        if st.kind == 0:
            from pydantic_core import MISSING
            if v is MISSING:
                return v
        if self.inner is None:
            raise bad("missing_sentinel_error", v)
        return self.inner.validate(v, st)
