"""The validators of dataclasses, and the newer one of the arguments of a call."""
from ._base import ArgsKwargs
from ._build import extra_behavior, is_strict, need, option
from ._errors import Omit, SchemaError, ValError, bad, loc_item, not_a
from ._fields import ArgumentsValidator, Field, Parameter, common, extras_of, find, line, shown, text_key
from ._functions import converted
from ._input import length_of, pairs, v_dataclass_args, v_dict, v_tuple
from ._lookup import NOTHING, at_path, how_dict, way_of, whole
from ._containers import walk
from ._models import Revalidate, a_class
from ._simple import Validator
from ._wrappers import WithDefault

_set = object.__setattr__


class DataField(Field):
    __slots__ = ("kw_only", "init", "init_only")


class DataclassArgsValidator(Validator):
    __slots__ = ("fields", "names", "positional", "collect", "dataclass", "extra", "extras", "loc_by_alias", "by_alias", "by_name", "name")

    def __init__(self, schema, config, defs, build):
        self.extra = extra_behavior(schema, config, "ignore")
        self.extras = extras_of(schema, "extras_schema", self.extra, config, defs, build)
        self.fields = []
        self.positional = 0
        for x in need(schema, "fields"):
            name = need(x, "name")
            s = need(x, "schema")
            try:
                v = build(s, config, defs)
            except Exception as e:
                raise SchemaError(f"Field '{name}':\n  {shown(e)}") from None
            if isinstance(v, WithDefault) and v.on_error == "omit":
                raise SchemaError(f"Field `{name}`: omit_on_error cannot be used with arguments")
            f = DataField(name, x.get("validation_alias"), v)
            f.kw_only = x.get("kw_only") is not False
            f.init = x.get("init") is not False
            f.init_only = bool(x.get("init_only"))
            f.frozen = bool(x.get("frozen"))
            if not f.kw_only:
                self.positional += 1
            self.fields.append(f)
        self.names = {f.name: f for f in self.fields}
        self.collect = bool(schema.get("collect_init_only"))
        self.dataclass = need(schema, "dataclass_name")
        self.name = f"dataclass-args[{self.dataclass}]"
        common(self, config)

    def get_name(self):
        return self.name

    def validate(self, v, st):
        st.partial = 0
        args, kwargs = v_dataclass_args(v, st, self.dataclass)
        out = {}
        init_only = []
        errors = []
        used = set()
        extra = self.extra if st.extra is None else st.extra
        way = way_of(st, self.by_alias, self.by_name)
        old = st.data, st.has_field_error, st.field_name
        st.data = out
        st.has_field_error = False
        count = 0
        try:
            for i, f in enumerate(self.fields):
                name = f.name
                st.field_name = old[2]
                if not f.init:
                    try:
                        r = f.validator.default_value(name, st)
                        if r is not None:
                            if f.init_only:
                                init_only.append(r[0])
                            else:
                                out[name] = r[0]
                            count += 1
                    except Omit:
                        pass
                    except ValError as e:
                        errors.extend(e.lines)
                    continue
                x = args[i] if args is not None and not f.kw_only and i < len(args) else NOTHING
                r = None
                if kwargs is not None:
                    r = find(0, kwargs, f.paths.ways[way], st)
                    if r is not None:
                        used.add(r[0][0])
                st.field_name = name
                if x is not NOTHING:
                    if r is not None:
                        errors.append(line("multiple_argument_values", r[1], [name]))
                        continue
                    try:
                        x = f.validator.validate(x, st)
                    except ValError as e:
                        st.has_field_error = True
                        errors.extend(e.outer(i).lines)
                        continue
                    count += 1
                elif r is not None:
                    try:
                        x = f.validator.validate(r[1], st)
                    except ValError as e:
                        st.has_field_error = True
                        errors.extend(at_path(e, r[0], self.loc_by_alias, name).lines)
                        continue
                    count += 1
                else:
                    try:
                        r = f.validator.default_value(name, st)
                    except Omit:
                        continue
                    except ValError as e:
                        st.has_field_error = True
                        errors.extend(e.lines)
                        continue
                    if r is None:
                        st.has_field_error = True
                        errors.append(line("missing", v, f.paths.missing_loc(way, self.loc_by_alias)))
                        continue
                    x = r[0]
                if f.init_only:
                    init_only.append(x)
                else:
                    out[name] = x
            st.field_name = old[2]
            if args is not None:
                for i in range(self.positional, len(args)):
                    errors.append(line("unexpected_positional_argument", args[i], [i]))
            if kwargs is not None and len(kwargs) != len(used):
                for k, x in pairs(kwargs, st):
                    key = text_key(k, errors)
                    if key is None or key in used:
                        continue
                    if extra == "forbid":
                        errors.append(line("unexpected_keyword_argument", x, [key]))
                    elif extra == "allow" and key not in self.names:
                        if self.extras is None:
                            out[key] = whole(x, st)
                            continue
                        try:
                            out[key] = self.extras.validate(x, st)
                        except ValError as e:
                            errors.extend(e.outer(key).lines)
        finally:
            st.data, st.has_field_error, st.field_name = old
        st.fields_set_count = (st.fields_set_count or 0) + count
        if errors:
            raise ValError(errors)
        return out, tuple(init_only) if self.collect else None

    def validate_assignment(self, obj, name, value, st):
        if not isinstance(obj, dict):
            raise not_a(obj, "dict")
        f = self.names.get(name)
        if f is not None:
            if f.frozen:
                raise bad("frozen_field", value).outer(name)
            old = st.data, st.field_name
            data = dict(obj)
            data.pop(name, None)
            st.data = data
            st.field_name = name
            try:
                value = f.validator.validate(value, st)
            except ValError as e:
                raise e.outer(name)
            finally:
                st.data, st.field_name = old
        elif (self.extra if st.extra is None else st.extra) != "allow":
            raise bad("no_such_attribute", value, {"attribute": name}).outer(name)
        obj[name] = value
        return obj, None


class DataclassValidator(Validator):
    __slots__ = ("strict", "inner", "cls", "origin", "fields", "post_init", "revalidate", "name", "frozen", "slots")

    def __init__(self, schema, config, defs, build):
        config = schema.get("config")
        self.cls = a_class(schema)
        self.origin = schema.get("generic_origin")
        self.name = schema.get("cls_name") or self.cls.__name__
        self.inner = build(need(schema, "schema"), config, defs)
        self.post_init = bool(schema.get("post_init"))
        self.fields = need(schema, "fields")
        self.strict = is_strict(schema, config)
        self.revalidate = Revalidate(schema, config)
        self.frozen = bool(schema.get("frozen"))
        self.slots = bool(schema.get("slots"))

    def get_name(self):
        return self.name

    def validate(self, v, st):
        me = st.self_instance
        if me is not None:
            st.self_instance = None
            try:
                return self.fill(me, self.inner.validate(v, st), v, st)
            finally:
                st.self_instance = me
        cls = self.cls
        if st.kind == 0:
            if isinstance(v, cls):
                again = self.revalidate.wanted(v, cls)
                if not again:
                    return v
            else:
                again = self.origin is not None and isinstance(v, self.origin)
            if again:
                r = self.inner.validate(self.as_dict(v), st)
                return self.fill(cls.__new__(cls), r, v, st)
        if (self.strict if st.strict is None else st.strict) and st.input_type == 0:
            raise bad("dataclass_exact_type", v, {"class_name": self.name})
        r = self.inner.validate(v, st)
        st.floor(1)
        return self.fill(cls.__new__(cls), r, v, st)

    def as_dict(self, v):
        return {k: getattr(v, k) for k in self.fields}

    def fill(self, me, r, v, st):
        fields, init_only = r
        if self.slots:
            for k, x in fields.items():
                _set(me, k, x)
        else:
            _set(me, "__dict__", fields)
        if not self.post_init:
            return me
        try:
            if init_only is None:
                me.__post_init__()
            else:
                me.__post_init__(*init_only)
            return me
        except Exception as e:
            r = converted(e, v)
            if r is e:
                raise
        raise r

    def validate_assignment(self, obj, name, value, st):
        if self.frozen:
            raise bad("frozen_instance", value)
        d = self.as_dict(obj)
        d[name] = value
        fields, _ = self.inner.validate_assignment(d, name, value, st)
        if self.slots:
            _set(obj, name, fields[name])
        else:
            _set(obj, "__dict__", fields)
        return obj


# --- arguments-v3 ---

VARIADIC = ("var_args", "var_kwargs_uniform", "var_kwargs_unpacked_typed_dict")
MISSING = {"positional_only": "missing_positional_only_argument", "positional_or_keyword": "missing_argument", "keyword_only": "missing_keyword_only_argument"}


class ArgumentsV3Validator(ArgumentsValidator):
    __slots__ = ("everyone",)
    kind = "arguments-v3"

    def __init__(self, schema, config, defs, build):
        self.everyone = []                  # (mode, parameter) in order, the variadic ones too
        self.parameters = []
        self.var_args = self.var_kwargs = None
        self.unpacked = False
        self.positional = 0
        had = set()
        names = set()
        had_default = False
        for a in need(schema, "arguments_schema"):
            name = need(a, "name")
            if name in names:
                raise SchemaError(f"Duplicate parameter '{name}'")
            names.add(name)
            mode = a.get("mode") or "positional_or_keyword"
            var_kwargs = mode in VARIADIC[1:]
            if mode not in MISSING and mode not in VARIADIC:
                raise SchemaError(f"Invalid var_kwargs mode: `{mode}`")
            kind = "var_kwargs" if var_kwargs else mode
            if kind == "positional_only":
                if had - {kind}:
                    raise SchemaError(f"Positional only parameter '{name}' cannot follow other parameter kinds")
            elif kind == "positional_or_keyword":
                if had & {"var_args", "keyword_only", "var_kwargs"}:
                    raise SchemaError(f"Positional or keyword parameter '{name}' cannot follow variadic or keyword only parameters")
            elif kind == "var_args":
                if kind in had:
                    raise SchemaError(f"Duplicate variadic positional parameter '{name}'")
                if had & {"keyword_only", "var_kwargs"}:
                    raise SchemaError(f"Variadic positional parameter '{name}' cannot follow variadic or keyword only parameters")
            elif kind == "keyword_only":
                if "var_kwargs" in had:
                    raise SchemaError(f"Keyword only parameter '{name}' cannot follow variadic keyword only parameter")
            elif kind in had:
                raise SchemaError(f"Duplicate variadic keyword parameter '{name}'")
            had.add(kind)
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
            if had_default and not has and "keyword_only" not in had:
                raise SchemaError(f"Required parameter '{name}' follows parameter with default")
            had_default = had_default or has
            p = Parameter(name, a.get("alias"), v)
            p.positional = mode in ("positional_only", "positional_or_keyword")
            p.key = mode != "positional_only"
            self.everyone.append((mode, p))
            if mode == "var_args":
                self.var_args = v
            elif var_kwargs:
                self.var_kwargs = v
                self.unpacked = mode == VARIADIC[2]
            else:
                self.parameters.append(p)
                self.positional += p.positional
        self.extra = extra_behavior(schema, config, "forbid")
        common(self, config)
        self.by_alias = option(schema, config, "validate_by_alias")
        self.by_name = option(schema, config, "validate_by_name")

    def validate(self, v, st):
        st.partial = 0
        extra = self.extra if st.extra is None else st.extra
        try:
            d = v_dict(v, False, st)
        except ValError:
            if st.kind == 0 and isinstance(v, ArgsKwargs):
                return self.call(v.args, v.kwargs, v, st, extra, False)
            raise bad("arguments_type", v) from None
        return self.mapping(d, v, st, extra)

    def mapping(self, d, v, st, extra):
        """The arguments by name, the variadic ones too."""
        out = []
        named = {}
        errors = []
        how = how_dict(d)
        way = way_of(st, self.by_alias, self.by_name)
        by_alias = self.loc_by_alias
        used = None if extra == "ignore" else set()
        for mode, p in self.everyone:
            name = p.name
            r = find(how, d, p.paths.ways[way], st)
            if r is None:
                if mode in MISSING:
                    r = p.validator.default_value(name, st)
                    if r is None:
                        errors.append(line(MISSING[mode], v, p.paths.missing_loc(way, by_alias)))
                    elif p.positional:
                        out.append(r[0])
                    else:
                        named[name] = r[0]
                elif mode == VARIADIC[2]:
                    try:
                        named.update(p.validator.validate({}, st))
                    except ValError as e:
                        errors.extend(e.outer(name).lines)
                continue
            path, x = r
            if used is not None:
                used.add(path[0])
            if mode == "var_args":
                try:
                    t = v_tuple(x, False, st)
                except ValError:
                    errors.extend(at_path(bad("tuple_type", x), path, by_alias, name).lines)
                    continue
                for i, y in enumerate(walk(t, x)):
                    try:
                        out.append(p.validator.validate(y, st))
                    except ValError as e:
                        errors.extend(at_path(e.outer(i), path, by_alias, name).lines)
            elif mode == "var_kwargs_uniform":
                if not isinstance(x, dict):
                    errors.extend(at_path(bad("dict_type", x), path, by_alias, name).lines)
                    continue
                for k, y in x.items():
                    wrong = []
                    if text_key(k, wrong) is None:
                        errors.append(wrong[0].outer(name))
                        continue
                    try:
                        named[k] = p.validator.validate(y, st)
                    except ValError as e:
                        errors.extend(at_path(e.outer(k), path, by_alias, name).lines)
            else:
                try:
                    y = p.validator.validate(x, st)
                except ValError as e:
                    errors.extend(at_path(e, path, by_alias, name).lines)
                    continue
                if p.positional:
                    out.append(y)
                elif mode == "keyword_only":
                    named[name] = y
                else:
                    named.update(y)
        if used is not None:
            for k, x in pairs(d, st):
                key = text_key(k, errors)
                if key is not None and key not in used and extra == "forbid":
                    errors.append(line("extra_forbidden", x, [key]))
        if errors:
            raise ValError(errors)
        return tuple(out), named
