"""The validators of things with named fields: typed dicts, models' fields, named tuples, arguments; and tuples."""
from ._build import extra_behavior, is_strict, need, option
from ._errors import ErrorType, Line, Omit, SchemaError, UseDefault, ValError, bad, loc_item, not_a
from ._functions import converted
from ._input import STRICT, as_key, as_python, err_text, length_of, pairs, v_args, v_dict, v_str, v_tuple
from ._lookup import ATTRIBUTES, NOTHING, Paths, at_path, get, how_dict, model_source, way_of, whole
from ._simple import Validator
from ._containers import check_min, too_long, walk
from ._wrappers import WithDefault

try:
    from _accel import take_plain
except ImportError:                                # in CPython, for the tests
    take_plain = None


def shown(e):
    try:
        s = str(e)
    except Exception:
        s = "<exception str() failed>"
    return f"{type(e).__name__}: {s}" if s else type(e).__name__


def line(name, input, loc, values=None):
    """An error whose place is known: inside out."""
    return Line(ErrorType(name, values), input, loc)


def find(how, src, paths, st):
    """(path, value) of the first path that has one, else None."""
    for p in paths:
        v = get(how, src, p, st)
        if v is not NOTHING:
            return p, v
    return None


def text_key(k, errors):
    """The key as plain text, None (and an error) if it isn't text."""
    if type(k) is str and k.isascii():
        return k
    try:
        if isinstance(k, str):
            k.encode()
            return k if type(k) is str else str.__str__(k)
    except UnicodeEncodeError:
        pass
    errors.extend(bad("invalid_key", k).outer(loc_item(k)).lines)
    return None


def common(self, config):
    config = config or {}
    self.loc_by_alias = config.get("loc_by_alias") is not False
    self.by_alias = config.get("validate_by_alias")
    self.by_name = config.get("validate_by_name")


def extras_of(schema, key, behavior, config, defs, build):
    s = schema.get(key)
    if s is None:
        return None
    if behavior != "allow":
        raise SchemaError(f"{key} can only be used if extra_behavior=allow")
    return build(s, config, defs)


class Field:
    __slots__ = ("name", "paths", "validator", "required", "frozen")

    def __init__(self, name, alias, validator):
        self.name = name
        self.paths = Paths(alias, name)
        self.validator = validator
        self.required = True
        self.frozen = False


def _fields(schema, config, defs, build):
    """The fields of a typed dict or a model with their schemas."""
    d = need(schema, "fields")
    if not isinstance(d, dict):
        raise not_a(d, "dict")
    for name, info in d.items():
        s = need(info, "schema")
        try:
            v = build(s, config, defs)
        except Exception as e:
            raise SchemaError(f'Field "{name}":\n  {shown(e)}') from None
        yield Field(name, info.get("validation_alias"), v), info


# --- typed dict ---

class TypedDictValidator(Validator):
    __slots__ = ("fields", "names", "extra", "extras", "strict", "loc_by_alias", "by_alias", "by_name", "name")

    def __init__(self, schema, config, defs, build):
        config = schema.get("config")
        self.strict = is_strict(schema, config)
        total = option(schema, config, "total", "typed_dict_total") is not False
        self.extra = extra_behavior(schema, config, "ignore")
        self.extras = extras_of(schema, "extras_schema", self.extra, config, defs, build)
        n = schema.get("cls_name")
        if n is None:
            n = schema.get("cls")
            n = "typed-dict" if n is None else n.__name__
        self.name = n
        self.fields = []
        for f, info in _fields(schema, config, defs, build):
            v = f.validator
            r = info.get("required")
            if r and isinstance(v, WithDefault) and v.has_default():
                raise SchemaError(f"Field '{f.name}': a required field cannot have a default value")
            f.required = total if r is None else r
            if f.required and isinstance(v, WithDefault) and v.on_error == "omit":
                raise SchemaError(f"Field '{f.name}': 'on_error = omit' cannot be set for required fields")
            self.fields.append(f)
        self.names = {f.name for f in self.fields}
        common(self, config)

    def get_name(self):
        return self.name

    def validate(self, v, st):
        d = v_dict(v, self.strict if st.strict is None else st.strict, st)
        how = how_dict(d)
        extra = self.extra if st.extra is None else st.extra
        out = {}
        errors = []
        partial = st.partial
        last = NOTHING
        if partial and len(d):
            for last in d.keys():
                pass
            last = loc_item(last)
        way = way_of(st, self.by_alias, self.by_name)
        used = None if extra == "ignore" else set()
        old = st.data, st.has_field_error, st.field_name
        st.data = out
        st.has_field_error = False
        count = 0
        try:
            for f in self.fields:
                name = f.name
                try:
                    r = find(how, d, f.paths.ways[way], st)
                except ValError as e:
                    if last == name:
                        errors.extend(e.outer(name).lines)
                    continue
                if r is not None:
                    path, x = r
                    if used is not None:
                        used.add(path[0])
                    is_last = last == path[0]
                    st.partial = partial if is_last else 0
                    st.field_name = name
                    try:
                        out[name] = f.validator.validate(x, st)
                        count += 1
                    except Omit:
                        st.has_field_error = True
                    except ValError as e:
                        st.has_field_error = True
                        if not is_last or f.required:
                            errors.extend(at_path(e, path, self.loc_by_alias, name).lines)
                    st.field_name = old[2]
                    continue
                try:
                    r = f.validator.default_value(name, st)
                    if r is not None:
                        out[name] = r[0]
                    else:
                        st.has_field_error = True
                        if f.required:
                            errors.append(line("missing", v, f.paths.missing_loc(way, self.loc_by_alias)))
                except Omit:
                    pass
                except ValError as e:
                    st.has_field_error = True
                    errors.extend(e.lines)
            st.fields_set_count = (st.fields_set_count or 0) + count
        finally:
            st.data, st.has_field_error, st.field_name = old
        if used is not None:
            self.others(d, used, extra, out, errors, st, partial, last)
        if errors:
            raise ValError(errors)
        return out

    def others(self, d, used, extra, out, errors, st, partial, last):
        for k, x in pairs(d, st):
            key = text_key(k, errors)
            if key is None or key in used:
                continue
            if extra == "forbid":
                errors.append(line("extra_forbidden", x, [key]))
            elif key not in self.names:
                if self.extras is None:
                    out[key] = whole(x, st)
                    continue
                is_last = last == key
                st.partial = partial if is_last else 0
                try:
                    out[key] = self.extras.validate(x, st)
                except ValError as e:
                    if not is_last:
                        errors.extend(e.outer(key).lines)


# --- the fields of a model ---

class ModelFieldsValidator(Validator):
    __slots__ = ("fields", "index", "model", "extra", "extras", "extras_keys", "strict", "attributes", "loc_by_alias", "by_alias", "by_name", "tables")
    kind = "model-fields"

    def __init__(self, schema, config, defs, build):
        self.strict = is_strict(schema, config)
        self.attributes = bool(option(schema, config, "from_attributes"))
        self.extra = extra_behavior(schema, config, "ignore")
        self.extras = extras_of(schema, "extras_schema", self.extra, config, defs, build)
        self.extras_keys = extras_of(schema, "extras_keys_schema", self.extra, config, defs, build)
        self.model = schema.get("model_name") or "Model"
        self.fields = []
        self.index = {}
        for f, info in _fields(schema, config, defs, build):
            f.frozen = bool(info.get("frozen"))
            self.fields.append(f)
            self.index[f.name] = f
        self.tables = [None] * 4
        common(self, config)

    def rows(self, way):
        """What take_plain needs of each field, for a way of looking."""
        r = self.tables[way]
        if r is None:
            r = self.tables[way] = []
            for f in self.fields:
                x = f.validator
                row = f.paths.keys[way], x.plain, f.name
                r.append(row + (x.default,) if type(x) is WithDefault and x.fixed() else row)
        return r

    def validate(self, v, st):
        return self.read(v, st)

    def read(self, v, st):
        """(fields, extras or None, names of the fields that were there)"""
        st.partial = 0
        extra = self.extra if st.extra is None else st.extra
        way = way_of(st, self.by_alias, self.by_name)
        if st.kind == 1:
            if not isinstance(v, dict):
                raise bad("model_type", v, {"class_name": self.model})
            how, d = 0, v
        else:
            try:
                how, d = model_source(v, self.strict if st.strict is None else st.strict, self.attributes if st.from_attributes is None else st.from_attributes, st)
            except ValError as e:
                for x in e.lines:
                    if x.type.name == "dict_type":
                        x.type = ErrorType("model_type", {"class_name": self.model})
                raise
        out = {}
        errors = []
        there = set()
        used = None if extra == "ignore" or how == ATTRIBUTES else set()
        more = {} if extra == "allow" else None
        old = st.data, st.has_field_error, st.field_name
        st.data = out
        st.has_field_error = False
        by_alias = self.loc_by_alias
        simple = how == 0 and st.kind != 2
        rows = self.rows(way) if simple and take_plain is not None and type(d) is dict and (st.kind == 0 or st.exact <= STRICT) else None
        fields = self.fields
        i = 0
        n = len(fields)
        try:
            while i < n:
                if rows is not None:
                    i = take_plain(d, rows, i, out, there, used)
                    if i == n:
                        break
                f = fields[i]
                i += 1
                name = f.name
                path = key = f.paths.keys[way] if simple else None
                if key is not None:
                    x = dict.get(d, key, NOTHING)
                else:
                    try:
                        r = find(how, d, f.paths.ways[way], st)
                    except ValError as e:
                        errors.extend(e.outer(name).lines)
                        continue
                    if r is None:
                        x = NOTHING
                    else:
                        path, x = r
                        key = path[0]
                st.field_name = name
                if x is not NOTHING:
                    if used is not None:
                        used.add(key)
                    try:
                        out[name] = f.validator.validate(x, st)
                        there.add(name)
                        continue
                    except UseDefault:
                        pass
                    except Omit:
                        st.has_field_error = True
                        continue
                    except ValError as e:
                        st.has_field_error = True
                        errors.extend(at_path(e, (key,) if path is key else path, by_alias, name).lines)
                        continue
                try:
                    r = f.validator.default_value(name, st)
                    if r is not None:
                        out[name] = r[0]
                    else:
                        st.has_field_error = True
                        errors.append(line("missing", v, f.paths.missing_loc(way, by_alias)))
                except Omit:
                    pass
                except ValError as e:
                    st.has_field_error = True
                    errors.extend(e.lines)
            st.field_name = old[2]
            count = len(there)
            if used is not None:
                for k, x in d.items() if st.kind == 1 else pairs(d, st):
                    key = text_key(k, errors)
                    if key is None or key in used:
                        continue
                    if more is None:
                        errors.append(line("extra_forbidden", x, [key]))
                    else:
                        self.another(key, k, x, more, there, errors, st)
        finally:
            st.data, st.has_field_error, st.field_name = old
        if errors:
            raise ValError(errors)
        st.fields_set_count = (st.fields_set_count or 0) + count
        return out, more, there

    def another(self, key, k, x, more, there, errors, st):
        good = True
        if self.extras_keys is not None:
            try:
                name = as_key(self.extras_keys, k, st)
                if not isinstance(name, str):
                    raise TypeError(f"Extra keys must be strings, got `{type(name).__qualname__}`")
            except ValError as e:
                errors.extend(e.outer(key).lines)
                good = False
        else:
            name = key
        if self.extras is not None:
            try:
                x = self.extras.validate(x, st)
            except ValError as e:
                errors.extend(e.outer(key).lines)
                return
        else:
            x = whole(x, st)
        if good:
            more[name] = x
            there.add(name)

    def validate_assignment(self, obj, name, value, st):
        if not isinstance(obj, dict):
            raise not_a(obj, "dict")
        extra = self.extra if st.extra is None else st.extra
        data = dict(obj)
        data.pop(name, None)
        old = st.data, st.field_name
        st.data = data
        try:
            f = self.index.get(name)
            if f is not None:
                if f.frozen:
                    raise bad("frozen_field", value).outer(name)
                st.field_name = name
                v = f.validator
            elif extra == "allow":
                v = self.extras
            else:
                raise bad("no_such_attribute", value, {"attribute": name}).outer(name)
            if v is not None:
                try:
                    value = v.validate(value, st)
                except ValError as e:
                    raise e.outer(name)
            obj[name] = value
        finally:
            st.data, st.field_name = old
        more = None
        if extra == "allow":
            mine = {}
            for f in self.fields:
                if f.name in obj:
                    mine[f.name] = obj.pop(f.name)
            more = dict(obj)
            obj.clear()
            obj.update(mine)
        return obj, more, {name}


# --- named tuples ---

class NamedTupleValidator(Validator):
    __slots__ = ("cls", "fields", "loc_by_alias", "by_alias", "by_name", "name")

    def __init__(self, schema, config, defs, build):
        self.cls = need(schema, "cls")
        self.name = schema.get("cls_name") or self.cls.__name__
        self.fields = []
        for x in need(schema, "fields"):
            name = need(x, "name")
            s = need(x, "schema")
            try:
                v = build(s, config, defs)
            except Exception as e:
                raise SchemaError(f"Field '{name}':\n  {shown(e)}") from None
            if isinstance(v, WithDefault) and v.on_error == "omit":
                raise SchemaError(f"Field '{name}': 'on_error = omit' cannot be set for named tuple fields")
            self.fields.append(Field(name, x.get("validation_alias"), v))
        common(self, config)

    def get_name(self):
        return self.name

    def validate(self, v, st):
        st.partial = 0
        if st.kind == 0 and isinstance(v, self.cls):
            return self.made(self.items(v_tuple(v, False, st), v, st, True), v)
        try:
            t = v_tuple(v, False, st)
        except ValError:
            try:
                d = v_dict(v, False, st)
            except ValError:
                raise bad("named_tuple_type", v, {"class_name": self.name}) from None
            r = self.keys(d, v, st)
        else:
            r = self.items(t, v, st, False)
        st.floor(1)
        return self.made(r, v)

    def made(self, items, v):
        try:
            return self.cls(*items)
        except Exception as e:
            r = converted(e, v)
            if r is e:
                raise
        raise r

    def items(self, t, v, st, names):
        out = []
        errors = []
        it = iter(walk(t, v))
        old = st.field_name
        try:
            for i, f in enumerate(self.fields):
                loc = f.name if names else i
                x = next(it, NOTHING)
                if x is not NOTHING:
                    st.field_name = f.name
                    try:
                        out.append(f.validator.validate(x, st))
                    except ValError as e:
                        errors.extend(e.outer(loc).lines)
                    st.field_name = old
                    continue
                r = f.validator.default_value(loc, st)
                if r is not None:
                    out.append(r[0])
                else:
                    errors.append(line("missing", v, [loc]))
        finally:
            st.field_name = old
        if next(it, NOTHING) is not NOTHING:
            raise too_long(v, "NamedTuple", len(self.fields), length_of(t))
        if errors:
            raise ValError(errors)
        return out

    def keys(self, d, v, st):
        out = []
        errors = []
        used = set()
        how = how_dict(d)
        way = way_of(st, self.by_alias, self.by_name)
        old = st.field_name
        try:
            for f in self.fields:
                r = find(how, d, f.paths.ways[way], st)
                if r is not None:
                    path, x = r
                    used.add(path[0])
                    st.field_name = f.name
                    try:
                        out.append(f.validator.validate(x, st))
                    except ValError as e:
                        errors.extend(at_path(e, path, self.loc_by_alias, f.name).lines)
                    st.field_name = old
                    continue
                try:
                    r = f.validator.default_value(f.name, st)
                    if r is not None:
                        out.append(r[0])
                    else:
                        errors.append(line("missing", v, f.paths.missing_loc(way, self.loc_by_alias)))
                except ValError as e:
                    errors.extend(e.lines)
        finally:
            st.field_name = old
        for k, x in pairs(d, st):
            key = text_key(k, errors)
            if key is not None and key not in used:
                errors.append(line("extra_forbidden", x, [key]))
        if errors:
            raise ValError(errors)
        return out


# --- tuples ---

class TupleValidator(Validator):
    __slots__ = ("strict", "items", "variadic", "low", "high", "name", "fail_fast")

    def __init__(self, schema, config, defs, build):
        self.items = [build(s, config, defs) for s in need(schema, "items_schema")]
        names = [x.get_name() for x in self.items]
        i = self.variadic = schema.get("variadic_item_index")
        if i is not None:
            names.insert(i + 1, "...")
        self.name = f"tuple[{', '.join(names)}]"
        self.strict = is_strict(schema, config)
        self.low = schema.get("min_length")
        self.high = schema.get("max_length")
        self.fail_fast = bool(schema.get("fail_fast"))

    def get_name(self):
        return self.name

    def validate(self, v, st):
        st.partial = 0
        t = v_tuple(v, self.strict if st.strict is None else st.strict, st)
        n = length_of(t)
        out = []
        errors = []
        self.fill(iter(walk(t, v)), out, errors, v, st, n)
        if self.low is not None and len(out) < self.low:
            errors.extend(bad("too_short", v, {"field_type": "Tuple", "min_length": self.low, "actual_length": len(out)}).lines)
        if errors:
            raise ValError(errors)
        return tuple(out)

    def one(self, item, x, i, out, errors, v, st, n):
        try:
            out.append(item.validate(x, st))
        except ValError as e:
            errors.extend(e.outer(i).lines)
            return
        except Omit:
            return
        if self.high is not None and len(out) > self.high:
            raise too_long(v, "Tuple", self.high, n)

    def some(self, items, it, i, out, errors, v, st, n):
        """Each validator with the next item; True to stop."""
        for item in items:
            x = next(it, NOTHING)
            if x is not NOTHING:
                self.one(item, x, i, out, errors, v, st, n)
            else:
                r = item.default_value(i, st)
                if r is not None:
                    out.append(r[0])
                else:
                    errors.append(line("missing", v, [i]))
            i += 1
            if self.fail_fast and errors:
                return True
        return False

    def fill(self, it, out, errors, v, st, n):
        k = self.variadic
        if k is None:
            if self.some(self.items, it, 0, out, errors, v, st, n):
                return
            if next(it, NOTHING) is not NOTHING:
                raise too_long(v, "Tuple", len(self.items), n)
            return
        if self.some(self.items[:k], it, 0, out, errors, v, st, n):
            return
        item, tail = self.items[k], self.items[k + 1:]
        i = k
        if not tail:
            for x in it:
                self.one(item, x, i, out, errors, v, st, n)
                i += 1
                if self.fail_fast and errors:
                    return
            return
        waiting = []
        for x in it:
            waiting.append(x)
            if len(waiting) > len(tail):
                self.one(item, waiting.pop(0), i, out, errors, v, st, n)
                i += 1
                if self.fail_fast and errors:
                    return
        self.some(tail, iter(waiting), i, out, errors, v, st, n)


# --- the arguments of a call ---

class Parameter(Field):
    __slots__ = ("positional", "key")


class ArgumentsValidator(Validator):
    __slots__ = ("parameters", "positional", "var_args", "var_kwargs", "unpacked", "extra", "loc_by_alias", "by_alias", "by_name")
    kind = "arguments"

    def __init__(self, schema, config, defs, build):
        self.parameters = []
        self.positional = 0
        had_default = had_keyword = False
        for i, a in enumerate(need(schema, "arguments_schema")):
            name = need(a, "name")
            mode = a.get("mode") or "positional_or_keyword"
            if mode in ("positional_only", "positional_or_keyword"):
                self.positional = i + 1
            if mode == "keyword_only":
                had_keyword = True
            alias = a.get("alias")
            s = need(a, "schema")
            try:
                v = build(s, config, defs)
            except Exception as e:
                raise SchemaError(f"Parameter '{name}':\n  {shown(e)}") from None
            has = False
            if isinstance(v, WithDefault):
                if v.on_error == "omit":
                    raise SchemaError(f"Parameter '{name}': omit_on_error cannot be used with arguments")
                has = v.has_default()
            if had_default and not has and not had_keyword:
                raise SchemaError(f"Non-default argument '{name}' follows default argument")
            had_default = had_default or has
            p = Parameter(name, alias if mode != "positional_only" else None, v)
            p.positional = mode != "keyword_only"
            p.key = mode != "positional_only"
            self.parameters.append(p)
        mode = schema.get("var_kwargs_mode") or "uniform"
        if mode not in ("uniform", "unpacked-typed-dict"):
            raise SchemaError(f"Invalid var_kwargs mode: `{mode}`, expected `uniform` or `unpacked-typed-dict`")
        self.unpacked = mode != "uniform"
        s = schema.get("var_kwargs_schema")
        self.var_kwargs = None if s is None else build(s, config, defs)
        if self.unpacked and s is None:
            raise SchemaError("`var_kwargs_schema` must be specified when `var_kwargs_mode` is `'unpacked-typed-dict'`")
        s = schema.get("var_args_schema")
        self.var_args = None if s is None else build(s, config, defs)
        self.extra = extra_behavior(schema, config, "forbid")
        common(self, config)
        self.by_alias = option(schema, config, "validate_by_alias")
        self.by_name = option(schema, config, "validate_by_name")

    def validate(self, v, st):
        st.partial = 0
        args, kwargs = v_args(v, st)
        return self.call(args, kwargs, v, st, self.extra, True)

    def call(self, args, kwargs, v, st, extra, fields):
        """fields: the functions of the user know which parameter it is."""
        out = []
        named = {}
        errors = []
        used = set()
        way = way_of(st, self.by_alias, self.by_name)
        old = st.field_name
        try:
            for i, p in enumerate(self.parameters):
                x = args[i] if args is not None and p.positional and i < len(args) else NOTHING
                r = None
                if kwargs is not None and p.key:
                    r = find(0, kwargs, p.paths.ways[way], st)
                    if r is not None:
                        used.add(r[0][0])
                name = p.name
                if fields:
                    st.field_name = name
                if x is not NOTHING:
                    if r is not None:
                        errors.append(line("multiple_argument_values", r[1], [name]))
                        continue
                    try:
                        out.append(p.validator.validate(x, st))
                    except ValError as e:
                        errors.extend(e.outer(i).lines)
                elif r is not None:
                    try:
                        named[name] = p.validator.validate(r[1], st)
                    except ValError as e:
                        errors.extend(at_path(e, r[0], self.loc_by_alias, name).lines)
                else:
                    r = p.validator.default_value(name, st)
                    if r is not None:
                        if p.key:
                            named[name] = r[0]
                        else:
                            out.append(r[0])
                    elif p.key:
                        errors.append(line("missing_argument" if p.positional else "missing_keyword_only_argument", v, p.paths.missing_loc(way, self.loc_by_alias)))
                    else:
                        errors.append(line("missing_positional_only_argument", v, [i]))
        finally:
            st.field_name = old
        if args is not None and len(args) > self.positional:
            for i in range(self.positional, len(args)):
                x = args[i]
                if self.var_args is None:
                    errors.append(line("unexpected_positional_argument", x, [i]))
                    continue
                try:
                    out.append(self.var_args.validate(x, st))
                except ValError as e:
                    errors.extend(e.outer(i).lines)
        rest = {}
        if kwargs is not None and len(kwargs) > len(used):
            for k, x in pairs(kwargs, st):
                key = text_key(k, errors)
                if key is None or key in used:
                    continue
                if self.unpacked:
                    rest[key] = whole(x, st)
                elif self.var_kwargs is not None:
                    try:
                        named[key] = self.var_kwargs.validate(x, st)
                    except ValError as e:
                        errors.extend(e.outer(key).lines)
                elif extra == "forbid":
                    errors.append(line("unexpected_keyword_argument", x, [key]))
        if self.unpacked:
            try:
                named.update(as_python(self.var_kwargs, rest, st))
            except ValError as e:
                errors.extend(e.lines)
        if errors:
            raise ValError(errors)
        return tuple(out), named
