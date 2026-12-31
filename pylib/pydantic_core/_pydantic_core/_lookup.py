"""Where a field's value is looked for: its name, its aliases, paths inside other values."""
from collections.abc import Mapping

from ._base import PydanticUndefined
from ._errors import SchemaError, bad
from ._input import applicable, err_text, is_i64, string_value, v_dict
from ._json import plain

NOTHING = object()
NAME, ALIAS, BOTH = 1, 2, 3
DICT, MAPPING, ATTRIBUTES = 0, 1, 2


def _path(x):
    if not isinstance(x, list):
        raise TypeError(f"'{type(x).__name__}' object is not an instance of 'list'")
    if not x:
        raise SchemaError("Each alias path should have at least one element")
    if not isinstance(x[0], str):
        raise TypeError("The first item in an alias path should be a string")
    for i in x[1:]:
        if not isinstance(i, str) and not (hasattr(type(i), "__index__") and is_i64(i.__index__())):
            raise TypeError("Item in an alias path should be a string or int")
    return tuple(x)


def alias_paths(a):
    """The paths of a validation_alias or discriminator: a name, a path, or a list of paths."""
    if isinstance(a, str):
        return ((a,),)
    if isinstance(a, list) and a and isinstance(a[0], str):
        return (_path(a),)
    if not isinstance(a, list):
        raise TypeError(f"'{type(a).__name__}' object is not an instance of 'list'")
    if not a:
        raise SchemaError("Lookup paths should have at least one element")
    return tuple(_path(x) for x in a)


def path_text(p):
    return ".".join(f"'{x}'" if isinstance(x, str) else str(x) for x in p)


class Paths:
    """The paths of a field for each way of looking, and the place its absence is reported at."""
    __slots__ = ("name", "ways", "first", "keys")

    def __init__(self, alias, name):
        self.name = name
        by_alias = () if alias is None else alias_paths(alias)
        by_name = ((name,),)
        self.ways = (None, by_name, by_alias or by_name, by_alias + by_name)
        self.keys = [w[0][0] if w and len(w) == 1 and len(w[0]) == 1 else None for w in self.ways]      # the key, for the ways that are just one
        self.first = by_alias[0] if by_alias else by_name[0]

    def missing_loc(self, way, by_alias):
        """Where the error of a missing field is, inside out."""
        return list(reversed(self.first)) if by_alias and way & ALIAS else [self.name]


def way_of(st, by_alias, by_name):
    a = st.by_alias
    if a is None:
        a = by_alias is None or by_alias
    n = st.by_name
    if n is None:
        n = bool(by_name)
    if a:
        return BOTH if n else ALIAS
    if n:
        return NAME
    raise ValueError("`validate_by_name` and `validate_by_alias` cannot both be set to `False`.")


def at_path(e, path, by_alias, name):
    """The error of a value found with a path."""
    if by_alias:
        for x in reversed(path):
            e.outer(x)
        return e
    return e.outer(name)


def _inside(v, path):
    for i in path[1:]:
        if isinstance(v, str):
            return NOTHING
        try:
            v = v[i]
        except Exception:
            return NOTHING
    return v


def _attribute(v, k):
    if isinstance(v, dict):
        if type(v) is dict:
            return v.get(k, NOTHING)
        try:
            return v[k]
        except Exception:
            return NOTHING
    return getattr(v, k, NOTHING)


def _attributes(obj, path):
    for k in path:
        if isinstance(k, str):
            obj = _attribute(obj, k)
        elif isinstance(obj, str):
            return NOTHING
        else:
            try:
                obj = obj[k]
            except Exception:
                return NOTHING
        if obj is NOTHING:
            return NOTHING
    return obj


def get(how, src, path, st):
    """The value at the path, or NOTHING."""
    if how == DICT:
        v = dict.get(src, path[0], NOTHING)
        if v is not NOTHING:
            if len(path) > 1:
                v = _inside(v, path)
            if st.kind == 2 and v is not NOTHING:
                string_value(v)
        return v
    if how == MAPPING:
        v = src.get(path[0], PydanticUndefined)
        if v is PydanticUndefined:
            return NOTHING
        return _inside(v, path) if len(path) > 1 else v
    obj, kwargs = src
    if kwargs is not None:
        v = get(DICT, kwargs, path, st)
        if v is not NOTHING:
            return v
    try:
        return _attributes(obj, path)
    except Exception as e:
        raise bad("get_attribute_error", obj, {"error": err_text(e)}) from None


def how_dict(v):
    return DICT if isinstance(v, dict) else MAPPING


def model_source(v, strict, from_attributes, st):
    """(how, source) of the fields of a model."""
    if st.kind or not from_attributes:
        d = v_dict(v, strict, st)
        return how_dict(d), d
    if isinstance(v, dict):
        return DICT, v
    if not strict and isinstance(v, Mapping):
        return MAPPING, v
    if applicable(v):
        return ATTRIBUTES, (v, None)
    if isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], dict) and applicable(v[0]):
        return ATTRIBUTES, v
    raise bad("model_attributes_type", v)


def whole(v, st):
    """The value as the user's code gets it."""
    return plain(v) if st.repeated and st.kind == 1 else v
