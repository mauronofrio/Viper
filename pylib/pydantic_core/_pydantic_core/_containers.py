"""The validators of lists, sets and dicts."""
from collections import Counter, OrderedDict, deque

from ._build import is_strict
from ._errors import Omit, SchemaError, ValError, bad, loc_item
from ._input import (STRICT, as_key, err_text, length_of, pairs, v_counter, v_deque, v_dict, v_frozenset, v_list, v_ordered_dict, v_set)
from ._json import plain
from ._simple import AnyValidator, Validator

try:
    from _accel import all_plain, plain_dict
except ImportError:                                # in CPython, for the tests
    all_plain = None

ANY = AnyValidator()


def walk(seq, v):
    """The items of what v_list & co. gave back; an error of the iterator has the index where it stopped."""
    if isinstance(seq, (list, tuple, set, frozenset)):
        return seq
    return _walk(seq, v)


def _walk(seq, v):
    i = 0
    try:
        for x in seq:
            yield x
            i += 1
    except GeneratorExit:
        raise
    except Exception as e:
        raise bad("iteration_error", v, {"error": err_text(e)}).outer(i) from None


def too_long(v, field, most, actual):
    return bad("too_long", v, {"field_type": field, "max_length": most, "actual_length": actual})


def check_min(v, field, low, n):
    if low is not None and n < low:
        raise bad("too_short", v, {"field_type": field, "min_length": low, "actual_length": n})


def items_to_list(item, seq, v, st, field, most, fail_fast):
    """The items validated one by one."""
    if item.plain and all_plain is not None and type(seq) is list and not st.partial and (st.kind == 0 or st.kind == 1 and st.exact <= STRICT) and (most is None or len(seq) <= most) and all_plain(seq, item.plain):
        return seq[:]
    actual = length_of(seq) if most is not None else None
    out = []
    errors = None
    partial = st.partial
    last = -1
    if partial:
        seq = list(walk(seq, v))
        last = len(seq) - 1
    i = n = 0
    for x in walk(seq, v):
        if partial:
            st.partial = partial if i == last else 0
        try:
            out.append(item.validate(x, st))
        except ValError as e:
            if i != last:
                e.outer(i)
                if errors is None:
                    errors = e.lines
                else:
                    errors.extend(e.lines)
        except Omit:
            i += 1
            continue
        i += 1
        if most is not None:
            n += 1
            if n > most:
                raise too_long(v, field, most, actual)
        if fail_fast and errors is not None:
            break
    if errors is not None:
        raise ValError(errors)
    return out


def items_as_list(seq, v, st, field, most):
    """The items as they are."""
    if most is None:
        out = list(walk(seq, v))
    else:
        actual = length_of(seq)
        out = []
        for x in walk(seq, v):
            if len(out) >= most:
                raise too_long(v, field, most, actual)
            out.append(x)
    return plain(out) if st.repeated and st.kind == 1 else out


class _Sized(Validator):
    __slots__ = ("strict", "low", "high", "fail_fast")

    def __init__(self, schema, config):
        self.strict = is_strict(schema, config)
        self.low = schema.get("min_length")
        self.high = schema.get("max_length")
        self.fail_fast = bool(schema.get("fail_fast"))


class ListValidator(_Sized):
    __slots__ = ("item", "name")
    kind = "list"

    def __init__(self, schema, config, defs, build):
        s = schema.get("items_schema")
        item = None if s is None else build(s, config, defs)
        self.item = None if type(item) is AnyValidator else item
        self.name = None
        _Sized.__init__(self, schema, config)

    def get_name(self):
        if self.name is None:
            n = "any" if self.item is None else self.item.get_name()
            if n == "...":
                return self.kind + "[...]"
            self.name = f"{self.kind}[{n}]"
        return self.name

    def validate(self, v, st):
        seq = v_list(v, self.strict if st.strict is None else st.strict, st)
        if self.item is not None:
            out = items_to_list(self.item, seq, v, st, "List", self.high, self.fail_fast)
        elif isinstance(seq, list) and st.kind == 0:
            check_min(v, "List", self.low, len(seq))
            if self.high is not None and len(seq) > self.high:
                raise too_long(v, "List", self.high, len(seq))
            return seq[:]
        else:
            out = items_as_list(seq, v, st, "List", self.high)
        check_min(v, "List", self.low, len(out))
        return out


class DequeValidator(ListValidator):
    __slots__ = ()
    kind = "deque"

    def validate(self, v, st):
        seq = v_deque(v, self.strict if st.strict is None else st.strict, st)
        maxlen = seq.maxlen if isinstance(seq, deque) else None
        if self.item is not None:
            out = items_to_list(self.item, seq, v, st, "Deque", self.high, self.fail_fast)
        else:
            out = items_as_list(seq, v, st, "Deque", self.high)
        check_min(v, "Deque", self.low, len(out))
        return deque(out, maxlen)


class SetValidator(_Sized):
    __slots__ = ("item", "name")
    kind = "set"
    field = "Set"

    def __init__(self, schema, config, defs, build):
        s = schema.get("items_schema")
        self.item = ANY if s is None else build(s, config, defs)
        self.name = f"{self.kind}[{self.item.get_name()}]"
        _Sized.__init__(self, schema, config)

    def get_name(self):
        return self.name

    def read(self, v, strict, st):
        return v_set(v, strict, st)

    def validate(self, v, st):
        seq = self.read(v, self.strict if st.strict is None else st.strict, st)
        out = set()
        errors = None
        item = self.item
        most = self.high
        partial = st.partial
        last = -1
        if partial:
            seq = list(walk(seq, v))
            last = len(seq) - 1
        i = 0
        for x in walk(seq, v):
            if partial:
                st.partial = partial if i == last else 0
            try:
                r = item.validate(x, st)
                try:
                    out.add(r)
                except TypeError:
                    raise bad("set_item_not_hashable", x) from None
                if most is not None and len(out) > most:
                    break
            except ValError as e:
                if i != last:
                    e.outer(i)
                    if errors is None:
                        errors = e.lines
                    else:
                        errors.extend(e.lines)
                    if self.fail_fast:
                        break
            except Omit:
                pass
            i += 1
        if most is not None and len(out) > most:
            raise too_long(v, self.field, most, None)
        if errors is not None:
            raise ValError(errors)
        check_min(v, self.field, self.low, len(out))
        return self.done(out)

    def done(self, out):
        return out


class FrozenSetValidator(SetValidator):
    __slots__ = ()
    kind = "frozenset"
    field = "Frozenset"

    def read(self, v, strict, st):
        return v_frozenset(v, strict, st)

    def done(self, out):
        return frozenset(out)


class DictValidator(_Sized):
    __slots__ = ("key", "value", "name")
    kind = "dict"
    field = "Dictionary"

    def __init__(self, schema, config, defs, build):
        s = schema.get("keys_schema")
        self.key = ANY if s is None else build(s, config, defs)
        s = schema.get("values_schema")
        self.value = ANY if s is None else build(s, config, defs)
        self.name = f"{self.kind}[{self.key.get_name()},{self.value.get_name()}]"
        _Sized.__init__(self, schema, config)

    def get_name(self):
        return self.name

    def read(self, v, strict, st):
        return v_dict(v, strict, st)

    def validate(self, v, st):
        d = self.read(v, self.strict if st.strict is None else st.strict, st)
        key, value, most, fail_fast = self.key, self.value, self.high, self.fail_fast
        partial = st.partial
        if (key.plain == 16 and value.plain and all_plain is not None and type(d) is dict and not partial and self.low is None and most is None and self.kind == "dict"
                and (st.kind == 0 or st.kind == 1 and st.exact <= STRICT) and plain_dict(d, value.plain)):
            return d.copy()
        out = {}
        errors = []
        items = pairs(d, st)
        last = -1
        if partial:
            items = list(items)
            last = len(items) - 1
        i = -1
        for k, x in items:
            i += 1
            if partial:
                st.partial = 0
            good = True
            try:
                nk = as_key(key, k, st)
            except ValError as e:
                good = False
                e.outer("[key]").outer(loc_item(k))
                errors.extend(e.lines)
                if fail_fast:
                    break
            except Omit:
                continue
            if partial:
                st.partial = partial if i == last else 0
            try:
                nv = value.validate(x, st)
            except ValError as e:
                if i != last:
                    e.outer(loc_item(k))
                    errors.extend(e.lines)
                    if fail_fast:
                        break
                continue
            except Omit:
                continue
            if good:
                out[nk] = nv
                if most is not None and len(out) > most:
                    raise too_long(v, self.field, most, None)
        if errors:
            raise ValError(errors)
        check_min(v, self.field, self.low, len(out))
        return self.done(out)

    def done(self, out):
        return out


class OrderedDictValidator(DictValidator):
    __slots__ = ()
    kind = "ordered-dict"
    field = "OrderedDict"

    def read(self, v, strict, st):
        return v_ordered_dict(v, strict, st)

    def done(self, out):
        return OrderedDict(out)


class CounterValidator(DictValidator):
    __slots__ = ()
    kind = "counter"
    field = "Counter"

    def read(self, v, strict, st):
        return v_counter(v, strict, st)

    def done(self, out):
        return Counter(out)


def make_frozendict(schema, config, defs, build):
    raise SchemaError("The `frozendict` builtin type is only available on Python 3.15 and above")
