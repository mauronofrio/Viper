"""msgspec._core for Viper: the module that msgspec writes in C, in Python that
Viper translates.  It follows msgspec 0.23.0 (BSD-3-Clause, see LICENSE)."""
import binascii
import collections as _collections
import datetime as _dt
import decimal as _decimal
import enum as _enum
import math as _math
import re as _re
import struct as _struct
import sys as _sys
import threading as _threading
import types as _types
import typing as _typing
import uuid as _uuid
from abc import ABCMeta as _ABCMeta
from json import decoder as _json_decoder, encoder as _json_encoder

from ._utils import (
    _CONCRETE_TYPES,
    _AnnotatedAlias,
    call_annotate_forwardref as _call_annotate_forwardref,
    convert_generic_alias as _convert_generic_alias,
    get_class_annotations as _get_class_annotations,
    get_dataclass_info as _get_dataclass_info,
    get_type_hints as _get_type_hints,
    get_typeddict_info as _get_typeddict_info,
    rebuild as _rebuild,
)

_Any = _typing.Any
_Union = _typing.Union
_Literal = _typing.Literal
_ClassVar = _typing.ClassVar
_Final = _typing.Final
_TypeVar = _typing.TypeVar
_GenericAlias = _typing._GenericAlias
_TypeAliasType = getattr(_typing, "TypeAliasType", None)
_UnionType = _types.UnionType
_BuiltinAlias = _types.GenericAlias
_NoneType = type(None)
_datetime = _dt.datetime
_date = _dt.date
_time = _dt.time
_timedelta = _dt.timedelta
_utc = _dt.timezone.utc
_Decimal = _decimal.Decimal
_UUID = _uuid.UUID
_EnumMeta = _enum.EnumMeta
_new = object.__new__
_set = object.__setattr__

_I64_MIN = -(2 ** 63)
_I64_MAX = 2 ** 63 - 1
_U64_MAX = 2 ** 64 - 1

# The names C gives to the types it defines itself
_DOTTED = {
    _datetime: "datetime.datetime",
    _date: "datetime.date",
    _time: "datetime.time",
    _timedelta: "datetime.timedelta",
    _Decimal: "decimal.Decimal",
    _collections.deque: "collections.deque",
    _collections.OrderedDict: "collections.OrderedDict",
    _collections.defaultdict: "collections.defaultdict",
}


def _tp_name(t):
    name = _DOTTED.get(t)
    return t.__name__ if name is None else name


class MsgspecError(Exception):
    """Base class for all Msgspec exceptions"""


class EncodeError(MsgspecError):
    """An error occurred while encoding an object"""


class DecodeError(MsgspecError, ValueError):
    """An error occurred while decoding an object"""


class ValidationError(DecodeError):
    """The message didn't match the expected schema"""


for _t in (MsgspecError, EncodeError, DecodeError, ValidationError):
    _t.__module__ = "msgspec"


class NoDefaultType:
    """A singleton indicating no default value is configured."""

    __slots__ = ()

    def __new__(cls, *args, **kwargs):
        if args or kwargs:
            raise TypeError("NoDefaultType takes no arguments")
        return NODEFAULT

    def __repr__(self):
        return "NODEFAULT"

    def __reduce__(self):
        return "NODEFAULT"


class UnsetType:
    """A singleton indicating a field value is unset.

    This may be useful for working with message schemas where an unset field
    in an object needs to be treated differently than one containing an explicit
    ``None`` value."""

    __slots__ = ()

    def __new__(cls, *args, **kwargs):
        if args or kwargs:
            raise TypeError("UnsetType takes no arguments")
        return UNSET

    def __repr__(self):
        return "UNSET"

    def __reduce__(self):
        return "UNSET"

    def __bool__(self):
        return False


UnsetType.__module__ = "msgspec"
NODEFAULT = _new(NoDefaultType)
UNSET = _new(UnsetType)


class Factory:
    __slots__ = ("factory",)

    def __init__(self, *args, **kwargs):
        if kwargs:
            raise TypeError("Factory takes no keyword arguments")
        if len(args) != 1:
            raise TypeError(f"Factory expected 1 argument, got {len(args)}")
        if not callable(args[0]):
            raise TypeError("default_factory must be callable")
        self.factory = args[0]

    def __repr__(self):
        return "<factory>"


class Field:
    """Configuration for a Struct field.

    Parameters
    ----------
    default : Any, optional
        A default value to use for this field.
    default_factory : callable, optional
        A zero-argument function called to generate a new default value
        per-instance, rather than using a constant value as in ``default``.
    name : str, optional
        The name to use when encoding/decoding this field. If present, this
        will override any struct-level configuration using the ``rename``
        option for this field."""

    __slots__ = ("default", "default_factory", "name")

    def __init__(self, *, default=NODEFAULT, default_factory=NODEFAULT, name=None):
        if default is not NODEFAULT and default_factory is not NODEFAULT:
            raise TypeError("Cannot set both `default` and `default_factory`")
        if default_factory is not NODEFAULT and not callable(default_factory):
            raise TypeError("default_factory must be callable")
        if name is not None and type(name) is not str:
            raise TypeError("name must be a str or None")
        self.default = default
        self.default_factory = default_factory
        self.name = name


class Raw:
    """A buffer containing an encoded message.

    Raw objects have two common uses:

    - During decoding. Fields annotated with the ``Raw`` type won't be decoded
      immediately, but will instead return a ``Raw`` object with a view into the
      original message where that field is encoded. This is useful for decoding
      fields whose type may only be inferred after decoding other fields.
    - During encoding. Raw objects wrap pre-encoded messages. These can be added
      as components of larger messages without having to pay the cost of decoding
      and re-encoding them."""

    __slots__ = ("_base", "_data", "_view")
    __hash__ = None

    def __new__(cls, msg=b"", /):
        return _raw_new(msg)

    def __init_subclass__(cls, **kwargs):
        raise TypeError("type 'msgspec.Raw' is not an acceptable base type")

    def __eq__(self, other):
        if type(other) is not Raw:
            return NotImplemented
        return self is other or self._data == other._data

    def __len__(self):
        return len(self._data)

    def __buffer__(self, flags):
        if flags & 1:
            raise BufferError("Object is not writable.")
        return memoryview(self._data)

    def __reduce__(self):
        if self._view:
            return Raw, (bytes(self._data),)
        return Raw, (self._base,)

    def copy(self):
        """Copy a Raw object.

        If the raw message is backed by a memoryview into a larger buffer (as happens
        during decoding), the message is copied and the reference to the larger buffer
        released. This may be useful to reduce memory usage if a Raw object created
        during decoding will be kept in memory for a while rather than immediately
        decoded and dropped."""
        if not self._view:
            return self
        return _raw_new(bytes(self._data))


def _raw_new(msg):
    out = _new(Raw)
    out._base = msg
    out._view = False
    if type(msg) is bytes:
        out._data = msg
    elif type(msg) is str:
        out._data = msg.encode("utf-8")
    else:
        view = memoryview(msg)
        if not view.contiguous:
            raise BufferError("memoryview: underlying buffer is not contiguous")
        out._data = view.toreadonly().cast("B") if view.nbytes else b""
        out._view = True
    return out


def _raw_view(owner, data, start, end):
    """A part of the message `data`; `owner` is what the user gave."""
    out = _new(Raw)
    if type(owner) is str:
        owner = data
    out._base = owner
    out._data = memoryview(owner).toreadonly().cast("B")[start:end] if end > start else b""
    out._view = True
    return out


class Ext:
    """A record representing a MessagePack Extension Type.

    Parameters
    ----------
    code : int
        The integer type code for this extension. Must be between -128 and 127.
    data : bytes, bytearray, or memoryview
        The byte buffer for this extension. One of bytes, bytearray, memoryview,
        or any object that implements the buffer protocol."""

    __slots__ = ("_code", "_data")
    __hash__ = None

    def __new__(cls, code, data, /):
        if type(code) is not int:
            raise TypeError(f"code must be an int, got {_tp_name(type(code))}")
        if code > 127 or code < -128:
            raise ValueError("code must be an int between -128 and 127")
        if type(data) is not bytes and type(data) is not bytearray:
            try:
                memoryview(data)
            except TypeError:
                raise TypeError(
                    "data must be a bytes, bytearray, or buffer-like object, got "
                    + _tp_name(type(data))) from None
        return _ext_new(code, data)

    code = property(lambda self: self._code, doc="The extension type code")
    data = property(lambda self: self._data, doc="The extension data payload")

    def __reduce__(self):
        return Ext, (self._code, self._data)

    def __eq__(self, other):
        if type(other) is not Ext:
            return NotImplemented
        return self._code == other._code and (
            self._data is other._data or bool(self._data == other._data))


def _ext_new(code, data):
    out = _new(Ext)
    out._code = code
    out._data = data
    return out


Raw.__module__ = "msgspec"
Ext.__module__ = "msgspec.msgpack"
_DOTTED[Raw] = "msgspec.Raw"
_DOTTED[Ext] = "msgspec.msgpack.Ext"


# ---- Meta

def _check_number(val, param, positive=False):
    if type(val) is int:
        try:
            x = float(val)
        except OverflowError:
            raise ValueError(
                f"`{param}` is out of range, {val!r} is not representable as a float"
            ) from None
    elif type(val) is float:
        x = val
        if not _math.isfinite(x):
            raise ValueError(f"`{param}` must be finite, {val!r} is not supported")
    else:
        raise TypeError(f"`{param}` must be an int or float, got {_tp_name(type(val))}")
    if positive and x <= 0:
        raise ValueError(f"`{param}` must be > 0")


def _check_length(val, param):
    if type(val) is not int:
        raise TypeError(f"`{param}` must be an int, got {_tp_name(type(val))}")
    if not _I64_MIN <= val <= _I64_MAX:
        raise ValueError(f"`{param}` is out of range, {val!r} is not a valid length")
    if val < 0:
        raise ValueError(f"`{param}` must be >= 0, got {val!r}")


def _check_type(val, param, t):
    if type(val) is not t:
        raise TypeError(f"`{param}` must be a {t.__name__}, got {_tp_name(type(val))}")


_META_FIELDS = ("gt", "ge", "lt", "le", "multiple_of", "pattern", "min_length",
                "max_length", "tz", "title", "description", "examples",
                "extra_json_schema", "extra")


class Meta:
    """Extra metadata and constraints for a type or field.

    Parameters
    ----------
    gt : int or float, optional
        The annotated value must be greater than ``gt``.
    ge : int or float, optional
        The annotated value must be greater than or equal to ``ge``.
    lt : int or float, optional
        The annotated value must be less than ``lt``.
    le : int or float, optional
        The annotated value must be less than or equal to ``le``.
    multiple_of : int or float, optional
        The annotated value must be a multiple of ``multiple_of``.
    pattern : str, optional
        A regex pattern that the annotated value must match against. Note that
        the pattern is treated as **unanchored**, meaning the ``re.search``
        method is used when matching.
    min_length: int, optional
        The annotated value must have a length greater than or equal to
        ``min_length``.
    max_length: int, optional
        The annotated value must have a length less than or equal to
        ``max_length``.
    tz: bool, optional
        Configures the timezone-requirements for annotated ``datetime``/``time``
        types. Set to ``True`` to require timezone-aware values, or ``False`` to
        require timezone-naive values. The default is ``None``, which accepts
        either timezone-aware or timezone-naive values.
    title: str, optional
        The title to use for the annotated value when generating a json-schema.
    description: str, optional
        The description to use for the annotated value when generating a
        json-schema.
    examples: list, optional
        A list of examples to use for the annotated value when generating a
        json-schema.
    extra_json_schema: dict, optional
        A dict of extra fields to set for the annotated value when generating
        a json-schema. This dict is recursively merged with the generated schema,
        with ``extra_json_schema`` overriding any conflicting autogenerated fields.
    extra: dict, optional
        Any additional user-defined metadata."""

    __slots__ = _META_FIELDS + ("_regex",)

    def __init__(self, *, gt=None, ge=None, lt=None, le=None, multiple_of=None,
                 pattern=None, min_length=None, max_length=None, tz=None, title=None,
                 description=None, examples=None, extra_json_schema=None, extra=None):
        if gt is not None:
            _check_number(gt, "gt")
        if ge is not None:
            _check_number(ge, "ge")
        if lt is not None:
            _check_number(lt, "lt")
        if le is not None:
            _check_number(le, "le")
        if multiple_of is not None:
            _check_number(multiple_of, "multiple_of", True)
        if pattern is not None:
            _check_type(pattern, "pattern", str)
        if min_length is not None:
            _check_length(min_length, "min_length")
        if max_length is not None:
            _check_length(max_length, "max_length")
        if tz is not None:
            _check_type(tz, "tz", bool)
        if gt is not None and ge is not None:
            raise ValueError("Cannot specify both `gt` and `ge`")
        if lt is not None and le is not None:
            raise ValueError("Cannot specify both `lt` and `le`")
        if not (gt is ge is lt is le is multiple_of is None) and not (
                pattern is min_length is max_length is tz is None):
            raise ValueError(
                "Cannot mix numeric constraints (gt, lt, ...) with non-numeric "
                "constraints (pattern, min_length, max_length, tz)")
        if title is not None:
            _check_type(title, "title", str)
        if description is not None:
            _check_type(description, "description", str)
        if examples is not None:
            _check_type(examples, "examples", list)
        if extra_json_schema is not None:
            _check_type(extra_json_schema, "extra_json_schema", dict)
        if extra is not None:
            _check_type(extra, "extra", dict)
        _set(self, "_regex", None if pattern is None else _re.compile(pattern))
        _set(self, "gt", gt)
        _set(self, "ge", ge)
        _set(self, "lt", lt)
        _set(self, "le", le)
        _set(self, "multiple_of", multiple_of)
        _set(self, "pattern", pattern)
        _set(self, "min_length", min_length)
        _set(self, "max_length", max_length)
        _set(self, "tz", tz)
        _set(self, "title", title)
        _set(self, "description", description)
        _set(self, "examples", examples)
        _set(self, "extra_json_schema", extra_json_schema)
        _set(self, "extra", extra)

    def __init_subclass__(cls, **kwargs):
        raise TypeError("type 'msgspec.Meta' is not an acceptable base type")

    def __setattr__(self, name, value):
        if name in _META_FIELDS:
            raise AttributeError("readonly attribute")
        raise AttributeError(f"'msgspec.Meta' object has no attribute {name!r}")

    def __rich_repr__(self):
        out = []
        for name in _META_FIELDS:
            val = getattr(self, name)
            if val is not None:
                out.append((name, val))
        return out

    def __repr__(self):
        return "msgspec.Meta(" + ", ".join(
            [f"{name}={val!r}" for name, val in self.__rich_repr__()]) + ")"

    def __eq__(self, other):
        if type(other) is not Meta:
            return NotImplemented
        if self is other:
            return True
        for name in _META_FIELDS:
            a = getattr(self, name)
            b = getattr(other, name)
            if a is not b and (a is None or b is None or not a == b):
                return False
        return True

    def __hash__(self):
        # Leave out examples & the extras, since they could be unhashable
        return hash(tuple([(i, val) for i, val in enumerate(
            [getattr(self, name) for name in _META_FIELDS[:11]]) if val is not None]))


Meta.__module__ = "msgspec"


# ---- Struct

class _StructInfo:
    """What StructMeta knows of a class; C keeps it in the class object."""

    __slots__ = ("fields", "defaults", "encode_fields", "match_args", "nkwonly",
                 "tag", "tag_field", "tag_value", "rename", "cache_hash", "frozen",
                 "eq", "order", "repr_omit_defaults", "array_like", "gc",
                 "omit_defaults", "forbid_unknown_fields", "post_init", "info",
                 "npos", "index", "n_trailing_defaults")


def _struct_info(cls):
    info = cls.__dict__.get("__msgspec_struct__")
    if info is None:
        raise AttributeError("__struct_fields__")
    return info


def _has_slot(t, name):
    for base in t.__mro__:
        if name in base.__dict__:
            return True
    return False


def _rename_kebab(field):
    return field.strip("_").replace("_", "-")


def _rename_camel(field, cap_first=False):
    parts = field.split("_")
    if len(parts) == 1 and not cap_first:
        return field
    first = True
    for i, part in enumerate(parts):
        if first and not part:
            parts[i] = "_"          # Preserve leading underscores
        else:
            if not first or cap_first:
                parts[i] = part.title()
            first = False
    return "".join(parts)


def _rename_field(rename, field):
    if type(rename) is str:
        if rename == "lower":
            return field.lower()
        if rename == "upper":
            return field.upper()
        if rename == "camel":
            return _rename_camel(field)
        if rename == "pascal":
            return _rename_camel(field, True)
        if rename == "kebab":
            return _rename_kebab(field)
        raise ValueError(f"rename='{rename}' is unsupported")
    if callable(rename):
        out = rename(field)
        what = "calling `rename`"
    elif hasattr(type(rename), "__getitem__"):
        try:
            out = rename[field]
        except Exception:
            return field
        what = "`rename[field]`"
    else:
        raise TypeError("`rename` must be a str, callable, or mapping")
    if out is None:
        return field
    if type(out) is not str:
        raise TypeError(f"Expected {what} to return a `str` or `None`, "
                        f"got `{_tp_name(type(out))}`")
    return out


def _is_classvar(ann, namespace):
    if ann is _ClassVar:
        return True
    if type(ann) is str:
        if ann.startswith("ClassVar"):
            if len(ann) != 8 and ann[8] != "[":
                return False
            return _module_ns(namespace).get("ClassVar") is _ClassVar
        if ann.startswith("typing.ClassVar"):
            if len(ann) != 15 and ann[15] != "[":
                return False
            mod = _module_ns(namespace).get("typing")
            return mod is not None and getattr(mod, "ClassVar") is _ClassVar
        return False
    return type(ann) is _GenericAlias and ann.__origin__ is _ClassVar


def _module_ns(namespace):
    name = namespace.get("__module__")
    if name is None:
        return {}
    mod = _sys.modules.get(name)
    if mod is None:
        raise KeyError(f"Module {name!r} is not loaded")
    return mod.__dict__


def _field_default(namespace, name):
    """The default of a field, taken away from the namespace."""
    if name not in namespace:
        return NODEFAULT
    obj = namespace[name]
    if type(obj) is Field:
        if obj.default is not NODEFAULT:
            obj = obj.default
        elif obj.default_factory is not NODEFAULT:
            if obj.default_factory is tuple:
                obj = ()
            elif obj.default_factory is frozenset:
                obj = frozenset()
            else:
                obj = Factory(obj.default_factory)
            del namespace[name]
            return obj
        else:
            del namespace[name]
            return NODEFAULT
    t = type(obj)
    if t is dict or t is list or t is set or t is bytearray:
        if len(obj):
            raise TypeError(
                f"Using a non-empty mutable collection ({obj!r}) as a default value is "
                "unsafe. Instead configure a `default_factory` for this field.")
        obj = Factory(t)
    elif isinstance(t, StructMeta) and _struct_info(t).frozen is not True:
        raise TypeError(
            f"Using a mutable struct object ({obj!r}) as a default value is unsafe. "
            "Either configure a `default_factory` for this field, or set "
            f"`frozen=True` on `{t.__name__}`")
    del namespace[name]
    return obj


_ESCAPED = _re.compile('["\\\\\x00-\x1f]')
_ABSENT = NODEFAULT


class StructMeta(type):
    """The metaclass of Struct types"""

    def __new__(mcls, name, bases, namespace, *, tag_field=None, tag=None,
                rename=_ABSENT, omit_defaults=None, forbid_unknown_fields=None,
                frozen=None, eq=None, order=None, kw_only=False,
                repr_omit_defaults=None, array_like=None, gc=None, weakref=None,
                dict=None, cache_hash=None):
        for attr in ("__init__", "__new__", "__slots__"):
            if attr in namespace:
                raise TypeError(f"Struct types cannot define {attr}")
        namespace = {**namespace}
        info = _new(_StructInfo)
        info.info = None
        info.frozen = info.eq = info.order = info.repr_omit_defaults = None
        info.array_like = info.gc = info.omit_defaults = None
        info.forbid_unknown_fields = info.rename = None
        info.cache_hash = False
        temp_tag = temp_tag_field = None
        has_weakref = has_dict = non_slots_bases = False
        lookup = {}         # field: default, in order
        kwonly = set()
        renamed = {}
        slots = []

        # Extract info from base classes in reverse MRO order
        for base in reversed(bases):
            if not isinstance(base, type):
                raise TypeError("All base classes must be types")
            if base is _StructMixin:
                continue
            if _has_slot(base, "__weakref__"):
                has_weakref = True
            if _has_slot(base, "__dict__"):
                has_dict = True
            if not isinstance(base, StructMeta):
                if _has_slot(base, "__dict__"):
                    non_slots_bases = True
                for attr in ("__init__", "__new__"):
                    if attr in base.__dict__:
                        raise TypeError(f"Struct base classes cannot define {attr}")
                continue
            st = _struct_info(base)
            if st.cache_hash:
                info.cache_hash = True
            if st.tag_field is not None:
                temp_tag_field = st.tag_field
            if st.tag is not None:
                temp_tag = st.tag
            if st.rename is not None:
                info.rename = st.rename
            if st.frozen is not None:
                info.frozen = st.frozen
            if st.eq is not None:
                info.eq = st.eq
            if st.order is not None:
                info.order = st.order
            if st.array_like is not None:
                info.array_like = st.array_like
            if st.gc is not None:
                info.gc = st.gc
            if st.omit_defaults is not None:
                info.omit_defaults = st.omit_defaults
            if st.repr_omit_defaults is not None:
                info.repr_omit_defaults = st.repr_omit_defaults
            if st.forbid_unknown_fields is not None:
                info.forbid_unknown_fields = st.forbid_unknown_fields
            nfields = len(st.fields)
            for i, field in enumerate(st.fields):
                lookup[field] = (st.defaults[i - st.npos] if i >= st.npos
                                 else NODEFAULT)
                if i >= nfields - st.nkwonly:
                    kwonly.add(field)
                else:
                    kwonly.discard(field)
                if field != st.encode_fields[i]:
                    renamed[field] = st.encode_fields[i]
                else:
                    renamed.pop(field, None)

        # Process configuration options
        if tag is not None:
            temp_tag = tag
        if tag_field is not None:
            temp_tag_field = tag_field
        if rename is not _ABSENT:
            info.rename = rename
        if frozen is not None:
            info.frozen = bool(frozen)
        if eq is not None:
            info.eq = bool(eq)
        if order is not None:
            info.order = bool(order)
        if repr_omit_defaults is not None:
            info.repr_omit_defaults = bool(repr_omit_defaults)
        if array_like is not None:
            info.array_like = bool(array_like)
        if gc is not None:
            info.gc = bool(gc)
        if omit_defaults is not None:
            info.omit_defaults = bool(omit_defaults)
        if forbid_unknown_fields is not None:
            info.forbid_unknown_fields = bool(forbid_unknown_fields)
        if info.eq is False and info.order:
            raise ValueError("Cannot set eq=False and order=True")
        if cache_hash and not info.frozen:
            raise ValueError("Cannot set cache_hash=True without frozen=True")
        if info.gc is False:
            if non_slots_bases:
                raise ValueError("Cannot set gc=False when inheriting from "
                                 "non-struct types with a __dict__")
            if dict or has_dict:
                raise ValueError("Cannot set gc=False and dict=True")
            if weakref or has_weakref:
                raise ValueError(
                    "Cannot set gc=False and weakref=True at the same time, due to "
                    "possible memory corruption")

        # Collect new fields and defaults
        annotations = namespace.get("__annotations__")
        if annotations is None:
            annotate = namespace.get("__annotate__") or namespace.get("__annotate_func__")
            annotations = {} if annotate is None else _call_annotate_forwardref(annotate)
        if not isinstance(annotations, _dict):
            raise TypeError("__annotations__ must be a dict")
        for field, ann in annotations.items():
            if type(field) is not str:
                raise TypeError("__annotations__ keys must be strings")
            if field in ("__weakref__", "__dict__", "__msgspec_cached_hash__"):
                raise TypeError(f"Cannot have a struct field named {field!r}")
            if _is_classvar(ann, namespace):
                continue
            if field not in lookup:
                slots.append(field)
            if kw_only:
                kwonly.add(field)
            else:
                kwonly.discard(field)
            given = namespace.get(field)
            if type(given) is Field and given.name is not None:
                new = given.name
            elif info.rename is not None:
                new = _rename_field(info.rename, field)
            else:
                new = renamed.get(field, field)
            if new == field:
                renamed.pop(field, None)
            else:
                renamed[field] = new
            lookup[field] = _field_default(namespace, field)

        # Construct fields and defaults
        fields = []
        defaults = []
        for field, default in lookup.items():
            if field in kwonly:
                continue
            if default is NODEFAULT:
                if defaults:
                    raise TypeError(
                        f"Required field '{field}' cannot follow optional fields. Either "
                        "reorder the struct fields, or set `kw_only=True` in the "
                        "struct definition.")
            else:
                defaults.append(default)
            fields.append(field)
        info.match_args = tuple(fields)
        if kwonly:
            for field, default in lookup.items():
                if field in kwonly:
                    fields.append(field)
                    if defaults or default is not NODEFAULT:
                        defaults.append(default)
        info.fields = tuple(fields)
        info.defaults = tuple(defaults)
        info.nkwonly = len(kwonly)
        info.npos = len(fields) - len(defaults)
        info.index = {field: i for i, field in enumerate(fields)}
        n = 0
        for default in reversed(defaults):
            if default is NODEFAULT:
                break
            n += 1
        info.n_trailing_defaults = n

        if weakref and not has_weakref:
            slots.append("__weakref__")
        elif weakref is not None and not weakref and has_weakref:
            raise ValueError(
                "Cannot set `weakref=False` if base class already has `weakref=True`")
        if dict and not has_dict:
            slots.append("__dict__")
        elif dict is not None and not dict and has_dict:
            raise ValueError(
                "Cannot set `dict=False` if base class already has `dict=True`")
        if cache_hash and not info.cache_hash:
            slots.append("__msgspec_cached_hash__")
            info.cache_hash = True
        elif cache_hash is not None and not cache_hash and info.cache_hash:
            raise ValueError(
                "Cannot set `cache_hash=False` if base class already has `cache_hash=True`")
        slots.sort()
        namespace["__slots__"] = tuple(slots)

        # Construct encode_fields
        if not renamed:
            info.encode_fields = info.fields
        else:
            info.encode_fields = tuple([renamed.get(f, f) for f in fields])
            if len(set(info.encode_fields)) != len(fields):
                raise ValueError("Multiple fields rename to the same name, field names "
                                 "must be unique")
            for field in info.encode_fields:
                if _ESCAPED.search(field):
                    raise ValueError(
                        "Renamed field names must not contain '\\', '\"', or control "
                        "characters ('\\u0000' to '\\u001F') - '%s' is invalid" % field)

        cls = super().__new__(mcls, name, bases, namespace)

        if info.frozen:
            type.__setattr__(cls, "__setattr__", _frozen_setattr)
            type.__setattr__(cls, "__delattr__", _frozen_delattr)
        elif cls.__setattr__ is _frozen_setattr:
            type.__setattr__(cls, "__setattr__", _set)
            type.__setattr__(cls, "__delattr__", object.__delattr__)

        # Construct tag, tag_field, & tag_value
        info.tag = info.tag_field = info.tag_value = None
        if temp_tag is not False and not (temp_tag is None and temp_tag_field is None):
            info.tag = temp_tag
            if temp_tag is None or temp_tag is True:
                value = _simple_qualname(cls)
            else:
                value = temp_tag
                if callable(temp_tag):
                    value = temp_tag(_simple_qualname(cls))
                if type(value) is int:
                    if not _I64_MIN <= value <= _I64_MAX:
                        raise ValueError(
                            "Integer `tag` values must be within [-2**63, 2**63 - 1]")
                elif type(value) is not str:
                    raise TypeError("`tag` must be a `str` or an `int`")
            info.tag_value = value
            if temp_tag_field is None:
                info.tag_field = "type"
            elif type(temp_tag_field) is str:
                info.tag_field = temp_tag_field
            else:
                raise TypeError("`tag_field` must be a `str`")
            if info.tag_field in info.encode_fields:
                raise ValueError(f"`tag_field='{info.tag_field}' conflicts with an "
                                 "existing field of that name")
        info.post_init = getattr(cls, "__post_init__", None)
        type.__setattr__(cls, "__msgspec_struct__", info)
        return cls

    def __init__(cls, *args, **kwargs):
        pass

    def __call__(cls, /, *args, **kwargs):
        st = cls.__dict__.get("__msgspec_struct__")
        if st is None:
            st = _struct_info(cls)
        fields = st.fields
        nfields = len(fields)
        nargs = len(args)
        self = _new(cls)
        if nargs > nfields - st.nkwonly:
            raise TypeError("Extra positional arguments provided")
        i = 0
        for val in args:
            _set(self, fields[i], val)
            i += 1
        if kwargs:
            index = st.index
            for name in kwargs:
                i = index.get(name, -1)
                if i < nargs:
                    if i < 0:
                        raise TypeError(f"Unexpected keyword argument '{name}'")
                    raise TypeError(f"Argument '{name}' given by name and position")
                _set(self, name, kwargs[name])
            if nargs + len(kwargs) < nfields:
                npos = st.npos
                for i in range(nargs, nfields):
                    name = fields[i]
                    if name not in kwargs:
                        val = st.defaults[i - npos] if i >= npos else NODEFAULT
                        if val is NODEFAULT:
                            raise TypeError(f"Missing required argument '{name}'")
                        if type(val) is Factory:
                            val = val.factory()
                        _set(self, name, val)
        elif nargs < nfields:
            npos = st.npos
            for i in range(nargs, nfields):
                val = st.defaults[i - npos] if i >= npos else NODEFAULT
                if val is NODEFAULT:
                    raise TypeError(f"Missing required argument '{fields[i]}'")
                if type(val) is Factory:
                    val = val.factory()
                _set(self, fields[i], val)
        if st.post_init is not None:
            st.post_init(self)
        return self

    @property
    def __struct_fields__(cls):
        return _struct_info(cls).fields

    @property
    def __struct_defaults__(cls):
        return _struct_info(cls).defaults

    @property
    def __struct_encode_fields__(cls):
        return _struct_info(cls).encode_fields

    @property
    def __match_args__(cls):
        return _struct_info(cls).match_args

    @property
    def __struct_config__(cls):
        return _struct_config(cls)

    @property
    def __signature__(cls):
        from inspect import Parameter, Signature
        st = _struct_info(cls)
        hints = _get_type_hints(cls)
        nfields = len(st.fields)
        params = []
        for i, field in enumerate(st.fields):
            default = st.defaults[i - st.npos] if i >= st.npos else NODEFAULT
            params.append(Parameter(
                field,
                (Parameter.KEYWORD_ONLY if i >= nfields - st.nkwonly
                 else Parameter.POSITIONAL_OR_KEYWORD),
                default=Parameter.empty if default is NODEFAULT else default,
                annotation=hints.get(field, Parameter.empty)))
        return Signature(params)


_dict = dict


def _simple_qualname(cls):
    return cls.__qualname__.rsplit(".<locals>.", 1)[-1]


def _frozen_setattr(self, name, value):
    raise AttributeError(f"immutable type: '{type(self).__name__}'")


def _frozen_delattr(self, name):
    raise AttributeError(f"immutable type: '{type(self).__name__}'")


class StructConfig:
    """Configuration settings for a given Struct type.

    This object is accessible through the ``__struct_config__`` field on a struct
    type or instance. It exposes the following attributes, matching the Struct
    configuration parameters of the same name. See the `Struct` docstring for
    details."""

    __slots__ = ("_cls", "_st")

    def __new__(cls, *args, **kwargs):
        raise TypeError("cannot create 'msgspec.structs.StructConfig' instances")

    frozen = property(lambda self: self._st.frozen is True)
    eq = property(lambda self: self._st.eq is not False)
    order = property(lambda self: self._st.order is True)
    array_like = property(lambda self: self._st.array_like is True)
    gc = property(lambda self: self._st.gc is not False)
    repr_omit_defaults = property(lambda self: self._st.repr_omit_defaults is True)
    omit_defaults = property(lambda self: self._st.omit_defaults is True)
    forbid_unknown_fields = property(
        lambda self: self._st.forbid_unknown_fields is True)
    weakref = property(lambda self: _has_slot(self._cls, "__weakref__"))
    dict = property(lambda self: _has_slot(self._cls, "__dict__"))
    cache_hash = property(lambda self: self._st.cache_hash)
    tag = property(lambda self: self._st.tag_value)
    tag_field = property(lambda self: self._st.tag_field)


StructConfig.__module__ = "msgspec.structs"


def _struct_config(cls):
    out = _new(StructConfig)
    out._cls = cls
    out._st = _struct_info(cls)
    return out


def _is_default(x, d):
    if x is d:
        return True
    if type(d) is Factory:
        factory = d.factory
        return type(x) is factory and (
            factory is list or factory is dict or factory is set) and not x
    return False


def _field_values(self, st):
    out = []
    for name in st.fields:
        try:
            out.append(getattr(self, name))
        except AttributeError:
            raise AttributeError(f"Struct field {name!r} is unset") from None
    return out


def _field_error(name):
    return AttributeError(f"Struct field {name!r} is unset")


_repr_running = set()


class _StructMixin:
    __slots__ = ()

    @property
    def __struct_fields__(self):
        """Struct fields"""
        return _struct_info(type(self)).fields

    @property
    def __struct_encode_fields__(self):
        """Struct encoded field names"""
        return _struct_info(type(self)).encode_fields

    @property
    def __struct_defaults__(self):
        """Struct defaults"""
        return _struct_info(type(self)).defaults

    @property
    def __struct_config__(self):
        """Struct configuration"""
        return _struct_config(type(self))

    def __repr__(self):
        key = (id(self), _threading.get_ident())
        if key in _repr_running:
            return "..."
        _repr_running.add(key)
        try:
            return type(self).__name__ + "(" + ", ".join(
                [f"{name}={val!r}" for name, val in _StructMixin.__rich_repr__(self)]) + ")"
        finally:
            _repr_running.discard(key)

    def __rich_repr__(self):
        """rich repr"""
        st = _struct_info(type(self))
        fields = st.fields
        vals = _field_values(self, st)
        out = []
        unchecked = st.npos if st.repr_omit_defaults else len(fields)
        for i, val in enumerate(vals):
            if i >= unchecked and _is_default(val, st.defaults[i - unchecked]):
                continue
            out.append((fields[i], val))
        return out

    def __hash__(self):
        cls = type(self)
        st = _struct_info(cls)
        if st.eq is False:
            return object.__hash__(self)
        if not st.frozen:
            raise TypeError(f"unhashable type: '{cls.__name__}'")
        if st.cache_hash:
            try:
                return self.__msgspec_cached_hash__
            except AttributeError:
                pass
        out = hash((cls, *_field_values(self, st)))
        if st.cache_hash:
            _set(self, "__msgspec_cached_hash__", out)
        return out

    def __eq__(self, other):
        cls = type(self)
        if cls is not type(other):
            return NotImplemented
        st = _struct_info(cls)
        if st.eq is False:
            return NotImplemented
        if self is other:
            return True
        for name in st.fields:
            try:
                a = getattr(self, name)
                b = getattr(other, name)
            except AttributeError:
                raise _field_error(name) from None
            if a is not b and not a == b:
                return False
        return True

    def __lt__(self, other):
        return _struct_order(self, other, 0)

    def __le__(self, other):
        return _struct_order(self, other, 1)

    def __gt__(self, other):
        return _struct_order(self, other, 2)

    def __ge__(self, other):
        return _struct_order(self, other, 3)

    def __copy__(self):
        """copy a struct"""
        cls = type(self)
        st = _struct_info(cls)
        out = _new(cls)
        for name, val in zip(st.fields, _field_values(self, st)):
            _set(out, name, val)
        return out

    def __replace__(self, /, **changes):
        """create a new struct with replacements"""
        cls = type(self)
        st = _struct_info(cls)
        out = _new(cls)
        for name in changes:
            if name not in st.index:
                raise TypeError(f"`{cls.__name__}` has no field '{name}'")
            _set(out, name, changes[name])
        for name in st.fields:
            if name not in changes:
                try:
                    val = getattr(self, name)
                except AttributeError:
                    raise _field_error(name) from None
                _set(out, name, val)
        if st.post_init is not None:
            st.post_init(out)
        return out

    def __reduce__(self):
        """reduce a struct"""
        cls = type(self)
        st = _struct_info(cls)
        vals = _field_values(self, st)
        if st.nkwonly:
            return _rebuild, (cls, dict(zip(st.fields, vals)))
        return cls, tuple(vals)


def _struct_order(self, other, op):
    cls = type(self)
    if cls is not type(other):
        return NotImplemented
    st = _struct_info(cls)
    if st.order is not True:
        return NotImplemented
    if self is not other:
        found = False
        for name in st.fields:
            try:
                a = getattr(self, name)
                b = getattr(other, name)
            except AttributeError:
                raise _field_error(name) from None
            if a is not b and not a == b:
                found = True
                break
        if found:
            if op == 0:
                return a < b
            if op == 1:
                return a <= b
            if op == 2:
                return a > b
            return a >= b
    return op == 1 or op == 3


Struct = StructMeta("Struct", (_StructMixin,), {
    "__module__": "msgspec",
    "__doc__": """A base class for defining efficient serializable objects.

    Fields are defined using type annotations. Fields may optionally have
    default values, which result in keyword parameters to the constructor.

    Structs automatically define ``__init__``, ``__eq__``, ``__repr__``, and
    ``__copy__`` methods. Additional methods can be defined on the class as
    needed. Note that ``__init__``/``__new__`` cannot be overridden, but other
    methods can. A tuple of the field names is available on the class via the
    ``__struct_fields__`` attribute if needed.

    Additional class options can be enabled by passing keywords to the class
    definition (see example below). These configuration options may also be
    inspected at runtime through the ``__struct_config__`` attribute."""})


def defstruct(name, fields, *, bases=None, module=None, namespace=None,
              tag_field=None, tag=None, rename=_ABSENT, omit_defaults=None,
              forbid_unknown_fields=None, frozen=None, eq=None, order=None,
              kw_only=False, repr_omit_defaults=None, array_like=None, gc=None,
              weakref=None, dict=None, cache_hash=None):
    """Dynamically define a new Struct class.

    Parameters
    ----------
    name : str
        The name of the new Struct class.
    fields : iterable
        An iterable of fields in the new class. Elements may be either ``name``,
        tuples of ``(name, type)``, ``(name, type, default)``, or
        ``(name, type, msgspec.field)``. Fields without a specified type will
        default to ``typing.Any``.
    bases : tuple, optional
        A tuple of any Struct base classes to use when defining the new class.
    module : str, optional
        The module name to use for the new class. If not provided, will be inferred
        from the caller's stack frame.
    namespace : dict, optional
        If provided, will be used as the base namespace for the new class. This may
        be used to add additional methods to the class definition."""
    if not isinstance(name, str):
        raise TypeError("defstruct() argument 1 must be str, not "
                        + _tp_name(type(name)))
    if namespace is None:
        namespace = {}
    elif not isinstance(namespace, _dict):
        raise TypeError("namespace must be a dict or None")
    else:
        namespace = {**namespace}
    if module is not None:
        if type(module) is not str:
            raise TypeError("module must be a str or None")
        namespace["__module__"] = module
    elif "__module__" not in namespace:
        namespace["__module__"] = _sys._getframe(1).f_globals.get("__name__")
    if bases is None:
        bases = (Struct,)
    elif type(bases) is not tuple:
        raise TypeError("bases must be a tuple or None")
    try:
        items = list(fields)
    except TypeError:
        raise TypeError("`fields` must be an iterable") from None
    annotations = {}
    for field in items:
        key = None
        n = len(field) if isinstance(field, tuple) else 0
        if isinstance(field, str):
            key = field
            t = _Any
        elif n == 2 or n == 3:
            key = field[0]
            t = field[1]
        if not isinstance(key, str):
            raise TypeError("items in `fields` must be one of `str`, "
                            "`tuple[str, type]`, or `tuple[str, type, Any]`")
        annotations[key] = t
        if n == 3:
            namespace[key] = field[2]
    namespace["__annotations__"] = annotations
    return StructMeta(name, bases, namespace, tag_field=tag_field, tag=tag,
                      rename=rename, omit_defaults=omit_defaults,
                      forbid_unknown_fields=forbid_unknown_fields, frozen=frozen,
                      eq=eq, order=order, kw_only=kw_only,
                      repr_omit_defaults=repr_omit_defaults, array_like=array_like,
                      gc=gc, weakref=weakref, dict=dict, cache_hash=cache_hash)


def _need_struct(struct):
    if not isinstance(type(struct), StructMeta):
        raise TypeError("`struct` must be a `msgspec.Struct`")


def replace(struct, /, **changes):
    """Create a new struct instance of the same type as ``struct``, replacing
    fields with values from ``**changes``."""
    _need_struct(struct)
    return _StructMixin.__replace__(struct, **changes)


def asdict(struct, /):
    """Convert a struct to a dict."""
    _need_struct(struct)
    st = _struct_info(type(struct))
    return dict(zip(st.fields, _field_values(struct, st)))


def astuple(struct, /):
    """Convert a struct to a tuple."""
    _need_struct(struct)
    return tuple(_field_values(struct, _struct_info(type(struct))))


def force_setattr(struct, name, value, /):
    """Set an attribute on a struct, even if the struct is frozen.

    The main use case for this is modifying a frozen struct in a ``__post_init__``
    method before returning."""
    _need_struct(struct)
    _set(struct, name, value)


# ---- Types

_ANY = 1 << 0
_NONE = 1 << 1
_BOOL = 1 << 2
_INT = 1 << 3
_FLOAT = 1 << 4
_STR = 1 << 5
_BYTES = 1 << 6
_BYTEARRAY = 1 << 7
_MEMORYVIEW = 1 << 8
_DATETIME = 1 << 9
_DATE = 1 << 10
_TIME = 1 << 11
_TIMEDELTA = 1 << 12
_UUID_T = 1 << 13
_DECIMAL = 1 << 14
_EXT = 1 << 15
_STRUCT = 1 << 16
_STRUCT_ARRAY = 1 << 17
_STRUCT_UNION = 1 << 18
_STRUCT_ARRAY_UNION = 1 << 19
_CUSTOM = 1 << 20
_CUSTOM_GENERIC = 1 << 21
_DICT = 1 << 22
_LIST = 1 << 23
_SET = 1 << 24
_FROZENSET = 1 << 25
_VARTUPLE = 1 << 26
_FIXTUPLE = 1 << 27
_INTENUM = 1 << 28
_INTLITERAL = 1 << 29
_ENUM = 1 << 30
_STRLITERAL = 1 << 31
_TYPEDDICT = 1 << 32
_DATACLASS = 1 << 33
_NAMEDTUPLE = 1 << 34
_BOOL_TRUE = 1 << 35
_BOOL_FALSE = 1 << 36
# constraints
_C_INT = 1 << 37
_C_FLOAT = 1 << 38
_C_STR = 1 << 39
_C_BYTES = 1 << 40
_C_ARRAY = 1 << 41
_C_MAP = 1 << 42
_TZ_AWARE = 1 << 43
_TZ_NAIVE = 1 << 44
_C_TZ = _TZ_AWARE | _TZ_NAIVE

_ANY_ARRAY = (_STRUCT_ARRAY | _STRUCT_ARRAY_UNION | _LIST | _SET | _FROZENSET
              | _VARTUPLE | _FIXTUPLE | _NAMEDTUPLE)
_ANY_OBJECT = _STRUCT | _STRUCT_UNION | _TYPEDDICT | _DATACLASS | _DICT
_ANY_BYTES = _BYTES | _BYTEARRAY | _MEMORYVIEW
_ANY_STR = (_STR | _STRLITERAL | _ENUM | _ANY_BYTES | _DATETIME | _DATE | _TIME
            | _TIMEDELTA | _UUID_T | _DECIMAL)
_ANY_INT = _INT | _INTLITERAL | _INTENUM
_ANY_BOOL = _BOOL | _BOOL_TRUE | _BOOL_FALSE
_TIMES = _DATETIME | _DATE | _TIME | _TIMEDELTA

_REPRS = (
    (_ANY_BOOL, "bool"),
    (_ANY_INT, "int"),
    (_FLOAT, "float"),
    (_STR | _ENUM | _STRLITERAL, "str"),
    (_ANY_BYTES, "bytes"),
    (_DATETIME, "datetime"),
    (_DATE, "date"),
    (_TIME, "time"),
    (_TIMEDELTA, "duration"),
    (_UUID_T, "uuid"),
    (_DECIMAL, "decimal"),
    (_EXT, "ext"),
    (_ANY_OBJECT, "object"),
    (_ANY_ARRAY, "array"),
    (_NONE, "null"),
)


class _TypeNode:
    """All the types possible in one place of a message."""

    __slots__ = ("types", "struct", "union", "custom", "custom_cls", "ints", "strs",
                 "typeddict", "dataclass", "namedtuple", "regex", "key", "val", "item",
                 "items", "int_min", "int_max", "int_multiple", "float_min",
                 "float_max", "float_multiple", "float_gt", "float_lt",
                 "str_min", "str_max", "bytes_min", "bytes_max", "array_min",
                 "array_max", "map_min", "map_max")


def _node(types):
    out = _new(_TypeNode)
    out.types = types
    out.struct = out.union = out.custom = out.custom_cls = out.ints = out.strs = None
    out.typeddict = out.dataclass = out.namedtuple = out.regex = None
    out.key = out.val = out.item = out.items = None
    out.int_min = out.int_max = out.int_multiple = None
    out.float_min = out.float_max = out.float_multiple = None
    out.float_gt = out.float_lt = False
    out.str_min = out.str_max = out.bytes_min = out.bytes_max = None
    out.array_min = out.array_max = out.map_min = out.map_max = None
    return out


def _type_repr(node):
    types = node.types
    if types & (_ANY | _CUSTOM | _CUSTOM_GENERIC):
        return "any"
    if not types:
        return "raw"
    return " | ".join([name for mask, name in _REPRS if types & mask])


class _Info:
    """The fields of a struct, TypedDict, dataclass or NamedTuple."""

    __slots__ = ("kind", "cls", "st", "keys", "types", "index", "required",
                 "nrequired", "defaults", "factories", "pre_init", "post_init",
                 "array_like", "tag_field", "tag_value", "forbid")


def _new_info(kind, cls):
    info = _new(_Info)
    info.kind = kind
    info.cls = cls
    info.st = info.required = info.defaults = info.factories = None
    info.pre_init = info.post_init = info.tag_field = info.tag_value = None
    info.keys = info.types = ()
    info.index = {}
    info.nrequired = -1
    info.array_like = info.forbid = False
    return info


class _Lookup:
    __slots__ = ("table", "tag_field", "cls", "array_like", "is_int")


def _new_lookup(table, is_int, tag_field=None, cls=None, array_like=False):
    if not table:
        raise TypeError(f"Enum types must have at least one item, {table!r} is invalid")
    if is_int:
        for key in table:
            if not isinstance(key, int):
                raise TypeError(
                    f"'{_tp_name(type(key))}' object cannot be interpreted as an integer")
            if not _I64_MIN <= key <= _I64_MAX:
                raise NotImplementedError(
                    "Integer values > (2**63 - 1) are not currently supported for "
                    "Enum/Literal/integer tags. If you need this feature, please "
                    "open an issue on GitHub.")
    else:
        for key in table:
            if type(key) is not str:
                raise RuntimeError("Enum values must be strings")
    out = _new(_Lookup)
    out.table = {**table}
    out.is_int = is_int
    out.tag_field = tag_field
    out.cls = cls
    out.array_like = array_like
    return out


def _enum_value(lookup, val, path):
    out = lookup.table.get(val, _ABSENT)
    if out is not _ABSENT:
        return out
    if lookup.cls is not None:
        try:
            out = lookup.cls._missing_(val)
        except Exception:
            out = None
        if out is not None:
            return out
    raise ValidationError(f"Invalid enum value {val!r}{_suffix(path)}")


class _LiteralInfo:
    __slots__ = ("ints", "strs", "flags")


class _Constraints:
    __slots__ = ("gt", "ge", "lt", "le", "multiple_of", "regex", "min_length",
                 "max_length", "tz", "empty")

    def __init__(self):
        self.gt = self.ge = self.lt = self.le = self.multiple_of = None
        self.regex = self.min_length = self.max_length = self.tz = None
        self.empty = True

    def update(self, meta, obj):
        for name in ("gt", "ge", "lt", "le", "multiple_of", "_regex", "min_length",
                     "max_length", "tz"):
            val = getattr(meta, name)
            if val is None:
                continue
            name = name.lstrip("_")
            if getattr(self, name) is not None:
                raise TypeError(f"Multiple `Meta` annotations setting `{name}` found, "
                                f"type `{obj!r}` is invalid")
            setattr(self, name, val)
            self.empty = False
        if self.gt is not None and self.ge is not None:
            raise TypeError("Cannot set both `gt` and `ge` on the same annotated type, "
                            f"type `{obj!r}` is invalid")
        if self.lt is not None and self.le is not None:
            raise TypeError("Cannot set both `lt` and `le` on the same annotated type, "
                            f"type `{obj!r}` is invalid")


def _bad_constraint(name, kind, obj):
    raise TypeError(f"Can only set `{name}` on a {kind} type - type `{obj!r}` is invalid")


def _bound_i64(val, offset=0):
    if type(val) is float:
        raise TypeError("'float' object cannot be interpreted as an integer")
    if not _I64_MIN <= val <= _I64_MAX:
        raise ValueError(
            "Integer bounds constraints (`ge`, `le`, ...) that don't fit in an "
            "int64 are currently not supported. If you need this feature, please "
            "open an issue on GitHub")
    if offset < 0 and val == _I64_MIN:
        raise ValueError("lt <= -2**63 is not supported")
    if offset > 0 and val == _I64_MAX:
        raise ValueError("gt >= 2**63 - 1 is not supported")
    return val + offset


class _Collect:
    """The state of the analysis of one type."""

    __slots__ = ("types", "context", "build", "structs", "intenum", "enum", "custom",
                 "array", "dict", "typeddict", "dataclass", "namedtuple", "literals",
                 "node")

    def __init__(self, context, build):
        self.context = context
        self.build = build
        self.reset()

    def reset(self):
        self.types = 0
        self.structs = []
        self.literals = []
        self.intenum = self.enum = self.custom = self.array = self.dict = None
        self.typeddict = self.dataclass = self.namedtuple = None
        self.node = _node(0)

    def unique(self, kind):
        raise TypeError(f"Type unions may not contain more than one {kind} type - "
                        f"type `{self.context!r}` is not supported")

    def bad_union(self, text):
        raise TypeError(f"{text} - type `{self.context!r}` is not supported")

    def constrain(self, c, kind, obj):
        if c.empty:
            return
        if kind != "int" and kind != "float":
            for name in ("gt", "ge", "lt", "le", "multiple_of"):
                if getattr(c, name) is not None:
                    _bad_constraint(name, "numeric", obj)
        if kind != "str" and c.regex is not None:
            _bad_constraint("pattern", "str", obj)
        if kind not in ("str", "bytes", "array", "map"):
            if c.min_length is not None:
                _bad_constraint("min_length", "str, bytes, or collection", obj)
            if c.max_length is not None:
                _bad_constraint("max_length", "str, bytes, or collection", obj)
        if kind != "time" and c.tz is not None:
            _bad_constraint("tz", "datetime or time", obj)
        node = self.node
        if kind == "int":
            self.types |= _C_INT
            if c.gt is not None:
                node.int_min = _bound_i64(c.gt, 1)
            elif c.ge is not None:
                node.int_min = _bound_i64(c.ge)
            if c.lt is not None:
                node.int_max = _bound_i64(c.lt, -1)
            elif c.le is not None:
                node.int_max = _bound_i64(c.le)
            if c.multiple_of is not None:
                node.int_multiple = _bound_i64(c.multiple_of)
        elif kind == "float":
            self.types |= _C_FLOAT
            if c.gt is not None:
                node.float_min = float(c.gt)
                node.float_gt = True
            elif c.ge is not None:
                node.float_min = float(c.ge)
            if c.lt is not None:
                node.float_max = float(c.lt)
                node.float_lt = True
            elif c.le is not None:
                node.float_max = float(c.le)
            if c.multiple_of is not None:
                node.float_multiple = float(c.multiple_of)
        elif kind == "str":
            self.types |= _C_STR
            if c.regex is not None:
                node.regex = c.regex
            if c.min_length is not None:
                node.str_min = c.min_length
            if c.max_length is not None:
                node.str_max = c.max_length
        elif kind == "bytes":
            self.types |= _C_BYTES
            if c.min_length is not None:
                node.bytes_min = c.min_length
            if c.max_length is not None:
                node.bytes_max = c.max_length
        elif kind == "array":
            self.types |= _C_ARRAY
            if c.min_length is not None:
                node.array_min = c.min_length
            if c.max_length is not None:
                node.array_max = c.max_length
        elif kind == "map":
            self.types |= _C_MAP
            if c.min_length is not None:
                node.map_min = c.min_length
            if c.max_length is not None:
                node.map_max = c.max_length
        else:
            self.types |= _TZ_AWARE if c.tz else _TZ_NAIVE

    def add_array(self, flag, obj):
        if self.array is not None:
            self.unique("array-like (list, set, tuple)")
        self.types |= flag
        self.array = obj

    def add_enum(self, t):
        if issubclass(t, int):
            is_int = True
        elif issubclass(t, str):
            is_int = False
        else:
            members = t._value2member_map_
            if not isinstance(members, dict):
                raise RuntimeError("Expected _value2member_map_ to be a dict")
            ints = strs = True
            for key in members:
                if type(key) is not int:
                    ints = False
                if type(key) is not str:
                    strs = False
            if ints:
                is_int = True
            elif strs:
                is_int = False
            else:
                self.bad_union("Enums must contain either all str or all int values")
        if is_int:
            if self.intenum is not None:
                self.unique("int enum")
            self.types |= _INTENUM
            self.intenum = t
        else:
            if self.enum is not None:
                self.unique("str enum")
            self.types |= _ENUM
            self.enum = t

    def collect(self, obj):
        if self.types & _ANY:       # `Any` already met, nothing to do
            return
        c = _Constraints()
        t, origin, args = _unwrap(obj, c)
        kind = "other"
        simple = _SIMPLE.get(t) if type(t) is type else None
        if simple is not None:
            self.types |= simple[0]
            kind = simple[1]
        elif t is _Any:
            self.reset()
            self.types = _ANY
        elif t is None or t is _NoneType:
            self.types |= _NONE
        elif t is _UUID:
            self.types |= _UUID_T
        elif t is Ext:
            self.types |= _EXT
        elif t is Raw:
            pass
        elif type(t) is _TypeVar:
            bound = t.__bound__
            if bound is None:
                constraints = t.__constraints__
                if not (constraints is None or constraints == ()):
                    raise TypeError(
                        f"Unbound TypeVar `{t!r}` has constraints `{constraints!r}` - "
                        "constraints are currently unsupported. If possible, either "
                        "explicitly bind the parameter, or use `bound` instead of "
                        "constraints.")
                bound = _Any
            self.collect(bound)
        elif isinstance(t, StructMeta) or isinstance(origin, StructMeta):
            t = _plain_alias(t, origin, args)
            for other in self.structs:
                if other is t or other == t:
                    break
            else:
                self.structs.append(t)
        elif isinstance(t, _EnumMeta):
            self.add_enum(t)
        elif origin is dict:
            kind = "map"
            if args is None:
                args = (_Any, _Any)
            elif len(args) != 2:
                raise TypeError(f"Type '{t!r}' is not supported")
            if self.dict is not None:
                self.unique("dict")
            self.types |= _DICT
            self.dict = args
        elif origin is list or origin is set or origin is frozenset:
            kind = "array"
            if args is None:
                args = (_Any,)
            elif len(args) != 1:
                raise TypeError(f"Type '{t!r}' is not supported")
            self.add_array(_LIST if origin is list else _SET if origin is set
                           else _FROZENSET, args[0])
        elif origin is tuple:
            if args is None:
                kind = "array"
                self.add_array(_VARTUPLE, _Any)
            elif len(args) == 2 and args[1] is ...:
                kind = "array"
                self.add_array(_VARTUPLE, args[0])
            elif len(args) == 1 and type(args[0]) is tuple and not args[0]:
                self.add_array(_FIXTUPLE, args[0])
            else:
                self.add_array(_FIXTUPLE, args)
        elif origin is _Union:
            for arg in args:
                if arg is not UnsetType:
                    self.collect(arg)
        elif origin is _Literal:
            self.literals.append(_plain_alias(t, origin, args))
        elif _is_typeddict(t) or _is_typeddict(origin):
            if self.typeddict is not None:
                self.unique("TypedDict")
            self.types |= _TYPEDDICT
            self.typeddict = _plain_alias(t, origin, args)
        elif _is_namedtuple(t) or _is_namedtuple(origin):
            if self.namedtuple is not None:
                self.unique("NamedTuple")
            self.types |= _NAMEDTUPLE
            self.namedtuple = _plain_alias(t, origin, args)
        elif _is_dataclass(t) or _is_dataclass(origin):
            if self.dataclass is not None:
                self.unique("dataclass or attrs")
            self.types |= _DATACLASS
            self.dataclass = _plain_alias(t, origin, args)
        else:
            if not isinstance(t if origin is None else origin, type):
                raise TypeError(f"Type '{t!r}' is not supported")
            if self.custom is not None:
                self.unique("custom")
            self.types |= _CUSTOM if origin is None else _CUSTOM_GENERIC
            self.custom = t
        self.constrain(c, kind, obj)

    def convert_structs(self):
        structs = self.structs
        if not structs:
            return
        node = self.node
        if len(structs) == 1:
            node.struct = _struct_type(structs[0], self.build)
            self.types |= _STRUCT_ARRAY if node.struct.array_like else _STRUCT
            return
        key = frozenset(structs)
        lookup = _struct_lookup_cache.get(key)
        if lookup is None:
            lookup = self.build.unions.get(key)
        if lookup is None:
            lookup = self.build_union()
            # A recursive field may have built the same union in the meantime
            lookup = self.build.unions.setdefault(key, lookup)
        node.union = lookup
        self.types |= _STRUCT_ARRAY_UNION if lookup.array_like else _STRUCT_UNION

    def build_union(self):
        table = {}
        tag_field = None
        array_like = False
        strings = True
        for t in self.structs:
            info = _struct_type(t, self.build)
            if info.tag_value is None:
                self.bad_union(
                    "If a type union contains multiple Struct types, all Struct "
                    "types must be tagged (via `tag` or `tag_field` kwarg)")
            if tag_field is None:
                tag_field = info.tag_field
                array_like = info.array_like
                strings = type(info.tag_value) is str
            else:
                if array_like != info.array_like:
                    self.bad_union("Type unions may not contain Struct types with "
                                   "`array_like=True` and `array_like=False`")
                if strings != (type(info.tag_value) is str):
                    self.bad_union("Type unions may not contain Struct types with "
                                   "both `int` and `str` tags")
                if tag_field != info.tag_field:
                    self.bad_union(
                        "If a type union contains multiple Struct types, all Struct "
                        "types must have the same `tag_field`")
            if info.tag_value in table:
                self.bad_union("If a type union contains multiple Struct types, all "
                               "Struct types must have unique `tag` values")
            table[info.tag_value] = info
        return _new_lookup(table, not strings, tag_field, None, array_like)

    def convert_literals(self):
        literals = self.literals
        if not literals:
            return
        info = None
        if len(literals) == 1:
            info = _get_cache(literals[0], _LiteralInfo)
        if info is None:
            ints = {}
            strs = {}
            flags = 0
            for literal in literals:
                flags |= _literal_values(literal, ints, strs)
            info = _new(_LiteralInfo)
            info.ints = _new_lookup(ints, True) if ints else None
            info.strs = _new_lookup(strs, False) if strs else None
            info.flags = flags
            if len(literals) == 1:
                literals[0].__msgspec_cache__ = info
        self.types |= info.flags
        if info.ints is not None:
            self.types |= _INTLITERAL
            self.node.ints = info.ints
        if info.strs is not None:
            self.types |= _STRLITERAL
            self.node.strs = info.strs

    def check(self):
        types = self.types
        if self.custom is not None and types & ~(_CUSTOM | _CUSTOM_GENERIC | _NONE):
            self.bad_union("Type unions containing a custom type may not contain any "
                           "additional types other than `None`")
        if (types & _ANY_ARRAY).bit_count() > 1:
            self.bad_union("Type unions may not contain more than one array-like type "
                           "(`Struct(array_like=True)`, `list`, `set`, `frozenset`, "
                           "`tuple`, `NamedTuple`)")
        if (types & _ANY_OBJECT).bit_count() > 1:
            self.bad_union("Type unions may not contain more than one dict-like type "
                           "(`Struct`, `dict`, `TypedDict`, `dataclass`)")
        # If int & int literals are both present, drop literals; the same for str
        if types & _INT and types & _INTLITERAL:
            types &= ~_INTLITERAL
        if types & _STR and types & _STRLITERAL:
            types &= ~_STRLITERAL
        self.types = types
        if (types & _ANY_INT).bit_count() > 1:
            self.bad_union("Type unions may not contain more than one int-like type "
                           "(`int`, `Enum`, `Literal[int values]`)")
        if (types & _ANY_STR).bit_count() > 1:
            self.bad_union("Type unions may not contain more than one str-like type "
                           "(`str`, `Enum`, `Literal[str values]`, `datetime`, `date`, "
                           "`time`, `timedelta`, `uuid`, `decimal`, `bytes`, "
                           "`bytearray`)")

    def finish(self):
        node = self.node
        node.types = self.types
        build = self.build
        if self.custom is not None:
            # With `Any` the decoders have one place only for custom types
            node.types |= _ANY
            node.custom = self.custom
            node.custom_cls = (self.custom.__origin__
                               if self.types & _CUSTOM_GENERIC else self.custom)
        if self.intenum is not None:
            node.ints = _enum_lookup(self.intenum, True)
        if self.enum is not None:
            node.strs = _enum_lookup(self.enum, False)
        if self.typeddict is not None:
            node.typeddict = _typeddict_type(self.typeddict, build)
        if self.dataclass is not None:
            node.dataclass = _dataclass_type(self.dataclass, build)
        if self.namedtuple is not None:
            node.namedtuple = _namedtuple_type(self.namedtuple, build)
        if self.dict is not None:
            node.key = _convert_type(self.dict[0], build)
            node.val = _convert_type(self.dict[1], build)
        if self.array is not None:
            if self.types & _FIXTUPLE:
                node.items = tuple([_convert_type(t, build) for t in self.array])
            else:
                node.item = _convert_type(self.array, build)
        return node


_SIMPLE = {
    bool: (_BOOL, "other"),
    int: (_INT, "int"),
    float: (_FLOAT, "float"),
    str: (_STR, "str"),
    bytes: (_BYTES, "bytes"),
    bytearray: (_BYTEARRAY, "bytes"),
    memoryview: (_MEMORYVIEW, "bytes"),
    _datetime: (_DATETIME, "time"),
    _date: (_DATE, "other"),
    _time: (_TIME, "time"),
    _timedelta: (_TIMEDELTA, "other"),
    _Decimal: (_DECIMAL, "other"),
}

_struct_lookup_cache = {}


class _Build:
    """What one analysis has built; it is kept only if all of it succeeds."""

    __slots__ = ("entries", "unions")


def _get_cache(obj, cls):
    try:
        cached = object.__getattribute__(obj, "__msgspec_cache__")
    except AttributeError:
        return None
    return _check_cache(obj, cls, cached)


def _check_cache(obj, cls, cached):
    if type(cached) is not cls:
        raise RuntimeError(f"{obj!r}.__msgspec_cache__ has been overwritten")
    return cached


def _find_info(obj, kind, build):
    entry = build.entries.get(id(obj))
    cached = _get_cache(obj, _Info) if entry is None else entry[1]
    if cached is not None and cached.kind != kind:
        raise RuntimeError(f"{obj!r}.__msgspec_cache__ has been overwritten")
    return cached


def _enum_lookup(t, is_int):
    try:
        lookup = t.__msgspec_cache__
    except AttributeError:
        lookup = _new_lookup(t._value2member_map_, is_int, None, t)
        t.__msgspec_cache__ = lookup
        return lookup
    if type(lookup) is not _Lookup or lookup.is_int is not is_int:
        raise RuntimeError(f"{t!r}.__msgspec_cache__ has been overwritten")
    return lookup


def _literal_values(literal, ints, strs):
    args = literal.__args__
    if not args:
        raise TypeError(
            f"Literal types must have at least one item, {literal!r} is invalid")
    flags = 0
    for obj in args:
        if obj is None or obj is _NoneType:
            flags |= _NONE
        elif obj is True:
            flags |= _BOOL_TRUE
        elif obj is False:
            flags |= _BOOL_FALSE
        elif type(obj) is int:
            ints[obj] = obj
        elif type(obj) is str:
            strs[obj] = obj
        elif getattr(obj, "__origin__", None) is _Literal:
            flags |= _literal_values(obj, ints, strs)
        else:
            raise TypeError("Literal may only contain None/booleans/integers/strings - "
                            f"{literal!r} is not supported")
    return flags


def _concrete(t):
    try:
        return _CONCRETE_TYPES.get(t)
    except Exception:
        return None


def _unwrap(obj, constraints):
    """Takes away Annotated, NewType, Final and type aliases."""
    t = obj
    while True:
        origin = _concrete(t)
        if origin is not None:
            return t, origin, None
        if type(t) is type:
            return t, None, None
        try:
            origin = t.__origin__
        except AttributeError:
            origin = None
        if origin is not None:
            if type(t) is _AnnotatedAlias:
                for annot in t.__metadata__:
                    if type(annot) is Meta:
                        constraints.update(annot, obj)
                t = origin
                continue
            try:
                args = t.__args__
            except AttributeError:
                args = None
            if args is not None:
                if not isinstance(args, tuple):
                    raise TypeError("__args__ must be a tuple")
                if origin is _Final:
                    t = args[0]
                    continue
                if type(origin) is _TypeAliasType:
                    t = origin.__value__[args]
                    continue
            concrete = _concrete(origin)
            return t, origin if concrete is None else concrete, args
        try:
            t = t.__supertype__
            continue
        except AttributeError:
            pass
        if type(t) is _TypeAliasType:
            t = t.__value__
            continue
        if type(t) is _UnionType:
            return t, _Union, t.__args__
        return t, None, None


def _plain_alias(t, origin, args):
    # A types.GenericAlias can't keep an attribute, a typing one can
    return _convert_generic_alias(origin, args) if type(t) is _BuiltinAlias else t


def _is_namedtuple(t):
    return (isinstance(t, type) and issubclass(t, tuple)
            and type(getattr(t, "_fields", None)) is tuple
            and type(getattr(t, "_field_defaults", None)) is dict)


def _is_typeddict(t):
    return isinstance(t, type) and issubclass(t, dict) and hasattr(t, "__total__")


def _is_dataclass(t):
    return isinstance(t, type) and (
        hasattr(t, "__dataclass_fields__") or hasattr(t, "__attrs_attrs__"))


def _struct_type(obj, build):
    entry = build.entries.get(id(obj))
    if entry is not None:
        return entry[1]
    if isinstance(obj, StructMeta):
        cls = obj
        st = cls.__dict__.get("__msgspec_struct__")
        if st is None:
            raise ValueError(
                f"Type `{cls!r}` isn't fully defined, and can't be used in any "
                "`Decoder`/`decode` operations. This commonly happens when "
                "trying to use the struct type within an `__init_subclass__` "
                "method. If you believe what you're trying to do should work, "
                "please raise an issue on GitHub.")
        if st.info is not None:
            return st.info
    else:
        cached = _find_info(obj, _STRUCT, build)
        if cached is not None:
            return cached
        cls = obj.__origin__
        if not isinstance(cls, StructMeta):
            raise RuntimeError("Expected __origin__ to be a Struct type")
        st = _struct_info(cls)
    annotations = _get_class_annotations(obj)
    info = _new_info(_STRUCT, cls)
    info.st = st
    info.keys = st.encode_fields
    info.index = {key: i for i, key in enumerate(st.encode_fields)}
    info.nrequired = len(st.fields) - st.n_trailing_defaults
    info.array_like = st.array_like is True
    info.forbid = st.forbid_unknown_fields is True
    info.tag_field = st.tag_field
    info.tag_value = st.tag_value
    info.post_init = st.post_init
    build.entries[id(obj)] = (obj, info)
    types = []
    info.types = types
    for field in st.fields:
        if field not in annotations:
            raise TypeError(f"{obj!r}.__annotations__ miss {field!r}")
        types.append(_convert_type(annotations[field], build))
    return info


def _typeddict_type(obj, build):
    info = _find_info(obj, _TYPEDDICT, build)
    if info is not None:
        return info
    annotations, required = _get_typeddict_info(obj)
    info = _new_info(_TYPEDDICT, dict)
    build.entries[id(obj)] = (obj, info)
    types = []
    for t in annotations.values():
        types.append(_convert_type(t, build))
    info.types = types
    info.keys = tuple(annotations)
    info.index = {key: i for i, key in enumerate(info.keys)}
    info.required = tuple([key for key in info.keys if key in required])
    info.nrequired = len(required)
    return info


def _dataclass_type(obj, build):
    info = _find_info(obj, _DATACLASS, build)
    if info is not None:
        return info
    cls, fields, defaults, pre_init, post_init = _get_dataclass_info(obj)
    info = _new_info(_DATACLASS, cls)
    info.defaults = defaults
    info.pre_init = pre_init
    info.post_init = post_init
    info.nrequired = len(fields) - len(defaults)
    build.entries[id(obj)] = (obj, info)
    types = []
    info.types = types
    for field in fields:
        types.append(_convert_type(field[1], build))
    info.keys = tuple([field[0] for field in fields])
    info.factories = tuple([bool(field[2]) for field in fields])
    info.index = {key: i for i, key in enumerate(info.keys)}
    return info


def _namedtuple_type(obj, build):
    info = _find_info(obj, _NAMEDTUPLE, build)
    if info is not None:
        return info
    annotations = _get_class_annotations(obj)
    cls = obj if isinstance(obj, type) else obj.__origin__
    fields = cls._fields
    info = _new_info(_NAMEDTUPLE, cls)
    build.entries[id(obj)] = (obj, info)
    types = []
    info.types = types
    for field in fields:
        types.append(_convert_type(annotations.get(field, _Any), build))
    info.keys = fields
    info.defaults = tuple([cls._field_defaults[field] for field in fields
                           if field in cls._field_defaults])
    info.nrequired = len(fields) - len(info.defaults)
    return info


def _convert_type(obj, build):
    state = _Collect(obj, build)
    state.collect(obj)
    state.convert_structs()
    state.convert_literals()
    state.check()
    return state.finish()


def _new_build():
    build = _new(_Build)
    build.entries = {}
    build.unions = {}
    return build


def _publish(build):
    done = []
    try:
        for obj, info in build.entries.values():
            if isinstance(obj, StructMeta):
                st = _struct_info(obj)
                if st.info is None:
                    st.info = info
                    done.append((obj, info))
            elif _get_cache(obj, _Info) is None:
                done.append((obj, info))
                obj.__msgspec_cache__ = info
    except BaseException:
        for obj, info in done:
            try:
                if isinstance(obj, StructMeta):
                    _struct_info(obj).info = None
                elif _get_cache(obj, _Info) is info:
                    del obj.__msgspec_cache__
            except Exception:
                pass
        raise
    for key, lookup in build.unions.items():
        if key not in _struct_lookup_cache:
            while len(_struct_lookup_cache) >= 64:
                del _struct_lookup_cache[next(iter(_struct_lookup_cache))]
            _struct_lookup_cache[key] = lookup


def _type_node(obj):
    if isinstance(obj, StructMeta):
        st = obj.__dict__.get("__msgspec_struct__")
        if st is not None and st.info is not None:
            node = _node(_STRUCT_ARRAY if st.info.array_like else _STRUCT)
            node.struct = st.info
            return node
    build = _new_build()
    node = _convert_type(obj, build)
    _publish(build)
    return node


# ---- Errors

_KEY = None         # the index of a path node that stands for a dict's key


def _suffix(path):
    """Where in the message; a path is None or (parent, index)."""
    if path is None:
        return ""
    steps = []
    while path is not None:
        steps.append(path[1])
        path = path[0]
    groups = []
    part = "`$"
    for index in reversed(steps):
        if index is None:
            groups.append(part + "`")
            part = "`key"
        elif index is ...:
            part += "[...]"
        elif type(index) is int:
            part += f"[{index}]"
        else:
            part += "." + index
    groups.append(part + "`")
    groups.reverse()
    return " - at " + " in ".join(groups)


def _fail(text, path):
    raise ValidationError(text + _suffix(path))


def _wrong_type(got, node, path):
    raise ValidationError(
        f"Expected `{_type_repr(node)}`, got `{got}`{_suffix(path)}")


def _missing_field(field, path):
    raise ValidationError(
        f"Object missing required field `{field}`{_suffix(path)}")


def _unknown_field(field, path):
    raise ValidationError(f"Object contains unknown field `{field}`{_suffix(path)}")


def _unhashable(obj, path):
    raise ValidationError(
        f"Expected a hashable value, got `{_tp_name(type(obj))}`{_suffix(path)}") from None


def _wrapped(exc, path):
    """The error to raise when a function of the user has failed."""
    if isinstance(exc, DecodeError) or not isinstance(exc, (ValueError, TypeError)):
        return exc
    out = ValidationError(f"{exc}{_suffix(path)}")
    out.__cause__ = exc
    return out


# ---- Encoding

_RECURSION = " while serializing an object"
_quote = _json_encoder.encode_basestring
_str_of = str.__str__
_int_repr = int.__repr__


def _parse_order(order):
    if order is None:
        return 0
    if type(order) is str:
        if order == "deterministic":
            return 1
        if order == "sorted":
            return -1
    raise ValueError(
        "`order` must be one of `{None, 'deterministic', 'sorted'}`, got %r" % (order,))


def _float_text(x):
    """The shortest text of a finite float, spelled as msgspec does."""
    text = repr(x)
    e = text.find("e")
    if e < 0:
        return text
    exp = int(text[e + 1:])
    text = text[:e]
    if exp == -5:
        sign = ""
        if text[0] == "-":
            sign = "-"
            text = text[1:]
        return sign + "0.0000" + text.replace(".", "")
    return f"{text}e{exp}"


def _float_json(x):
    return _float_text(x) if _math.isfinite(x) else "null"


def _date_text(obj):
    return f"{obj.year:04d}-{obj.month:02d}-{obj.day:02d}"


def _time_text(obj, when):
    out = f"{obj.hour:02d}:{obj.minute:02d}:{obj.second:02d}"
    if obj.microsecond:
        out += f".{obj.microsecond:06d}"
    tz = obj.tzinfo
    if tz is None:
        return out
    if tz is _utc:
        return out + "Z"
    offset = tz.utcoffset(when)
    if offset is None:
        return out
    if not isinstance(offset, _timedelta):
        raise TypeError("tzinfo.utcoffset returned a non-timedelta object")
    secs = offset.seconds
    sign = "+"
    if offset.days == -1:
        sign = "-"
        secs = 86400 - secs
    # RFC 3339: round to the nearest possible hour:min pair
    minutes, secs = divmod(secs, 60)
    if secs > 30:
        minutes += 1
    if minutes == 1440:
        minutes = 1439
    if minutes == 0:
        return out + "Z"
    return out + f"{sign}{minutes // 60:02d}:{minutes % 60:02d}"


def _datetime_text(obj):
    return _date_text(obj) + "T" + _time_text(obj, obj)


def _timedelta_text(obj):
    days = obj.days
    secs = obj.seconds
    micros = obj.microseconds
    out = "P"
    if days < 0:
        out = "-P"
        days = -days
        if secs or micros:
            days -= 1
            if micros:
                micros = 1000000 - micros
                secs += 1
            secs = 86400 - secs
    if days:
        out += f"{days}D"
    if secs or micros:
        out += f"T{secs}"
        if micros:
            out += f".{micros:06d}".rstrip("0")
        out += "S"
    elif not days:
        out += "0D"
    return out


def _uuid_int(obj):
    val = obj.int
    if not isinstance(val, int):
        raise TypeError("an integer is required")
    return val


def _uuid_text(obj, canonical=True):
    out = f"{_uuid_int(obj):032x}"
    if canonical:
        return f"{out[:8]}-{out[8:12]}-{out[12:16]}-{out[16:20]}-{out[20:]}"
    return out


def _base64(data):
    if len(data) >= 2 ** 32:
        raise EncodeError("Can't encode bytes-like objects longer than 2**32 - 1")
    return binascii.b2a_base64(data, newline=False).decode("ascii")


def _contiguous(view):
    if not view.c_contiguous:
        raise BufferError("memoryview: underlying buffer is not C-contiguous")
    return view.tobytes()


def _unsupported(t):
    raise TypeError(f"Encoding objects of type {_tp_name(t)} is unsupported")


def _type_attr(t, name):
    for base in t.__mro__:
        if name in base.__dict__:
            return base.__dict__[name]
    return None


def _standard_getattr(t):
    return (_type_attr(t, "__getattribute__") is object.__getattribute__
            and _type_attr(t, "__getattr__") is None)


def _dataclass_items(obj, fields):
    if type(fields) is not dict:
        raise RuntimeError(f"{obj!r}.__dataclass_fields__ is not a dict")
    t = type(obj)
    out = []
    if _standard_getattr(t):
        attrs = getattr(obj, "__dict__", None)
        if attrs is None:
            attrs = {}
        for name in fields:
            if type(name) is not str:
                continue
            if name in attrs:
                val = attrs[name]
            else:
                descr = _type_attr(t, name)
                kind = type(descr)
                if descr is None or not (hasattr(kind, "__get__")
                                         and hasattr(kind, "__set__")):
                    continue
                try:
                    val = descr.__get__(obj, t)
                except (AttributeError, KeyError):
                    continue
            if val is not UNSET:
                out.append((name, val))
        return out
    for name in fields:
        if type(name) is str:
            try:
                val = getattr(obj, name)
            except (AttributeError, KeyError):
                continue
            if val is not UNSET:
                out.append((name, val))
    return out


def _slot_names(t):
    names = t.__dict__.get("__slots__", ())
    if isinstance(names, str):
        names = (names,)
    out = []
    for name in names:
        if name.startswith("_") or name not in t.__dict__:
            continue
        out.append(name)
    out.sort()
    return out


def _object_items(obj):
    """What is in `__dict__`, then the slots; names that start with _ are left out."""
    out = []
    attrs = getattr(obj, "__dict__", None)
    if attrs:
        for name in attrs:
            val = attrs[name]
            if type(name) is str and val is not UNSET and not name.startswith("_"):
                out.append((name, val))
    t = type(obj)
    while t is not None:
        for name in _slot_names(t):
            try:
                val = t.__dict__[name].__get__(obj, t)
            except AttributeError:
                continue
            if val is not UNSET:
                out.append((name, val))
        t = t.__base__
    return out


def _struct_items(obj, st):
    out = []
    keys = st.encode_fields
    fields = st.fields
    unchecked = st.npos if st.omit_defaults else len(fields)
    if st.tag_value is not None:
        out.append((st.tag_field, st.tag_value))
    for i, name in enumerate(fields):
        try:
            val = getattr(obj, name)
        except AttributeError:
            raise _field_error(name) from None
        if val is UNSET or (i >= unchecked
                            and _is_default(val, st.defaults[i - unchecked])):
            continue
        out.append((keys[i], val))
    return out


def _sorted_dict_items(obj):
    for key in obj:
        if not isinstance(key, str):
            raise TypeError(
                "Only dicts with str keys are supported when `order` is not `None`")
    return sorted(dict.items(obj), key=_first)


def _first(item):
    return item[0]


def _dataclass_fields(t, obj):
    """The fields of a dataclass or of what looks like one, or None."""
    fields = _type_attr(t, "__dataclass_fields__")
    if fields is None or (type(fields) is dict and _standard_getattr(t)):
        return fields
    try:
        return obj.__dataclass_fields__
    except Exception:
        return None


class _Encoder:
    """What the two encoders have in common."""

    __slots__ = ("_hook", "_decimal", "_uuid", "_order", "_in_decimal", "_parts",
                 "_chunks")

    def __init__(self, *, enc_hook=None, decimal_format="string",
                 uuid_format="canonical", order=None):
        if not callable(decimal_format) and not (
                type(decimal_format) is str and decimal_format in ("string", "number")):
            raise ValueError("`decimal_format` must be 'string', 'number', or a "
                             f"callable, got {decimal_format!r}")
        if type(uuid_format) is not str or uuid_format not in self._uuid_formats:
            raise ValueError(f"`uuid_format` must be {self._uuid_text}, "
                             f"got {uuid_format!r}")
        self._order = _parse_order(order)
        if enc_hook is not None and not callable(enc_hook):
            raise TypeError("enc_hook must be callable")
        self._hook = enc_hook
        self._decimal = decimal_format
        self._uuid = uuid_format
        self._in_decimal = False

    @property
    def enc_hook(self):
        return self._hook

    @property
    def decimal_format(self):
        return self._decimal

    @property
    def uuid_format(self):
        return self._uuid

    @property
    def order(self):
        return ("sorted" if self._order < 0 else
                "deterministic" if self._order else None)

    def encode(self, obj, /):
        """Serialize an object to bytes.

        Parameters
        ----------
        obj : Any
            The object to serialize.

        Returns
        -------
        data : bytes
            The serialized object."""
        return self._writer().run(obj)

    def encode_into(self, obj, buffer, offset=0, /):
        """Serialize an object into an existing bytearray buffer.

        Upon success, the buffer will be truncated to the end of the serialized
        message. Note that the underlying memory buffer *won't* be truncated,
        allowing for efficiently appending additional bytes later.

        Parameters
        ----------
        obj : Any
            The object to serialize.
        buffer : bytearray
            The buffer to serialize into.
        offset : int, optional
            The offset into the buffer to start writing at. Defaults to 0. Set to -1
            to start writing at the end of the buffer.

        Returns
        -------
        None"""
        if type(buffer) is not bytearray:
            raise TypeError("buffer must be a `bytearray`")
        size = len(buffer)
        if offset == -1:
            offset = size
        if offset < 0:
            raise ValueError("offset must be >= -1")
        if offset > size:
            buffer.extend(bytes(offset - size))
        writer = self._writer()
        try:
            writer.write(obj)
        finally:
            # After an error too, as in C: what has been written stays
            buffer[offset:] = writer.finish()


def _decimal_recursion():
    raise TypeError("callable returned a value containing a Decimal")


class _JsonWriter:
    """The state of one JSON encoding."""

    __slots__ = ("parts", "chunks", "hook", "decimal", "uuid", "order", "in_decimal")

    def run(self, obj):
        self.write(obj)
        return self.finish()

    def finish(self):
        out = "".join(self.parts).encode("utf-8")
        if self.chunks is None:
            return out
        self.chunks.append(out)
        return b"".join(self.chunks)

    def raw(self, data):
        # Not necessarily good UTF-8: it is copied as it is
        if self.chunks is None:
            self.chunks = []
        self.chunks.append("".join(self.parts).encode("utf-8"))
        self.chunks.append(bytes(data))
        self.parts = []

    def write(self, obj):
        t = type(obj)
        if t is str:
            self.parts.append(_quote(obj))
        elif t is int:
            self.parts.append(_int_repr(obj))
        elif obj is None:
            self.parts.append("null")
        elif obj is True:
            self.parts.append("true")
        elif obj is False:
            self.parts.append("false")
        elif t is float:
            self.parts.append(_float_json(obj))
        elif t is list:
            self.sequence(obj)
        elif t is dict:
            self.mapping(obj)
        elif isinstance(t, StructMeta):
            self.struct(obj, t)
        else:
            self.uncommon(obj, t)

    def sequence(self, obj):
        parts = self.parts
        sep = "["
        for item in obj:
            t = type(item)
            if t is str:
                parts.append(sep)
                parts.append(_quote(item))
            else:
                self.parts.append(sep)
                self.write(item)
                parts = self.parts
            sep = ","
        parts.append("[]" if sep == "[" else "]")

    def mapping(self, obj):
        if self.order:
            return self.items(_sorted_dict_items(obj), True)
        parts = self.parts
        sep = "{"
        for key, val in dict.items(obj):
            parts.append(sep)
            if type(key) is str:
                parts.append(_quote(key))
            else:
                self.key(key)
                parts = self.parts
            parts.append(":")
            t = type(val)
            if t is str:
                parts.append(_quote(val))
            else:
                self.write(val)
                parts = self.parts
            sep = ","
        parts.append("{}" if sep == "{" else "}")

    def items(self, items, escape=False):
        sep = "{"
        for key, val in items:
            self.parts.append(sep)
            self.parts.append(_quote(_str_of(key)) if escape else f'"{key}"')
            self.parts.append(":")
            self.write(val)
            sep = ","
        self.parts.append("{}" if sep == "{" else "}")

    def key(self, obj):
        t = type(obj)
        parts = self.parts
        if isinstance(obj, str):
            parts.append(_quote(_str_of(obj)))
        elif t is int:
            parts.append(f'"{_int_repr(obj)}"')
        elif t is float:
            parts.append(f'"{_float_text(obj)}"')
        elif isinstance(t, _EnumMeta):
            if isinstance(obj, int):
                parts.append(f'"{_int_repr(obj)}"')
            else:
                self.key(obj._value_)
        elif t is _datetime:
            parts.append(f'"{_datetime_text(obj)}"')
        elif t is _date:
            parts.append(f'"{_date_text(obj)}"')
        elif t is _time:
            parts.append(f'"{_time_text(obj, None)}"')
        elif t is _timedelta:
            parts.append(f'"{_timedelta_text(obj)}"')
        elif t is bytes:
            parts.append(f'"{_base64(obj)}"')
        elif t is _Decimal:
            if callable(self.decimal):
                if self.in_decimal:
                    _decimal_recursion()
                temp = self.decimal(obj)
                self.in_decimal = True
                self.key(temp)
                self.in_decimal = False
            else:
                parts.append(_quote(str(obj)))
        elif isinstance(obj, _UUID):
            parts.append(f'"{_uuid_text(obj, self.uuid == "canonical")}"')
        elif self.hook is not None:
            self.key(self.hook(obj))
        else:
            raise TypeError("Only dicts with str-like or number-like keys are supported")

    def struct(self, obj, t):
        st = t.__dict__["__msgspec_struct__"]
        if st.array_like:
            self.parts.append("[")
            sep = ""
            if st.tag_value is not None:
                self.write(st.tag_value)
                sep = ","
            for name in st.fields:
                try:
                    val = getattr(obj, name)
                except AttributeError:
                    raise _field_error(name) from None
                self.parts.append(sep)
                self.write(val)
                sep = ","
            self.parts.append("]")
            return
        if self.order < 0:
            return self.items(sorted(_struct_items(obj, st), key=_first))
        parts = self.parts
        sep = '{"'
        if st.tag_value is not None:
            parts.append("{")
            parts.append(_quote(st.tag_field))
            parts.append(":")
            self.write(st.tag_value)
            sep = ',"'
        keys = st.encode_fields
        unchecked = st.npos if st.omit_defaults else len(keys)
        i = 0
        for name in st.fields:
            try:
                val = getattr(obj, name)
            except AttributeError:
                raise _field_error(name) from None
            if val is UNSET or (i >= unchecked
                                and _is_default(val, st.defaults[i - unchecked])):
                i += 1
                continue
            parts.append(sep)
            parts.append(keys[i])
            parts.append('":')
            i += 1
            sep = ',"'
            if type(val) is str:
                parts.append(_quote(val))
            else:
                self.write(val)
                parts = self.parts
        parts.append("{}" if sep == '{"' else "}")

    def uncommon(self, obj, t):
        parts = self.parts
        if isinstance(obj, list):
            self.sequence(list.__iter__(obj))
        elif isinstance(obj, dict):
            self.mapping(obj)
        elif isinstance(obj, tuple):
            self.sequence(tuple.__iter__(obj))
        elif t is _datetime:
            parts.append(f'"{_datetime_text(obj)}"')
        elif t is _date:
            parts.append(f'"{_date_text(obj)}"')
        elif t is _time:
            parts.append(f'"{_time_text(obj, None)}"')
        elif t is _timedelta:
            parts.append(f'"{_timedelta_text(obj)}"')
        elif t is bytes or t is bytearray:
            parts.append(f'"{_base64(obj)}"')
        elif t is memoryview:
            parts.append(f'"{_base64(_contiguous(obj))}"')
        elif isinstance(t, _EnumMeta):
            if isinstance(obj, int):
                parts.append(_int_repr(obj))
            elif isinstance(obj, str):
                parts.append(_quote(_str_of(obj)))
            else:
                self.write(obj._value_)
        elif t is _Decimal:
            self.write_decimal(obj)
        elif isinstance(obj, _UUID):
            parts.append(f'"{_uuid_text(obj, self.uuid == "canonical")}"')
        elif t is Raw:
            self.raw(obj._data)
        elif isinstance(obj, (set, frozenset)):
            self.sequence(sorted(obj) if self.order else obj)
        else:
            if not isinstance(obj, type):
                fields = _dataclass_fields(t, obj)
                if fields is not None:
                    items = _dataclass_items(obj, fields)
                    if self.order < 0:
                        items.sort(key=_first)
                    return self.items(items)
                if "__attrs_attrs__" in t.__dict__:
                    items = _object_items(obj)
                    if self.order < 0:
                        items.sort(key=_first)
                    return self.items(items)
            if self.hook is None:
                _unsupported(t)
            self.write(self.hook(obj))

    def write_decimal(self, obj):
        if callable(self.decimal):
            if self.in_decimal:
                _decimal_recursion()
            temp = self.decimal(obj)
            self.in_decimal = True
            self.write(temp)
            self.in_decimal = False
        elif self.decimal == "number":
            if not obj.is_finite():
                raise ValueError(
                    "Cannot encode as a number an non-finite value of a decimal: "
                    f"{obj!r}; use `decimal_format='string' or a custom callable`")
            self.parts.append(str(obj))
        else:
            self.parts.append(f'"{obj}"')


def _json_writer(hook, decimal, uuid, order):
    out = _new(_JsonWriter)
    out.parts = []
    out.chunks = None
    out.hook = hook
    out.decimal = decimal
    out.uuid = uuid
    out.order = order
    out.in_decimal = False
    return out


class JSONEncoder(_Encoder):
    """A JSON encoder.

    Parameters
    ----------
    enc_hook : callable, optional
        A callable to call for objects that aren't supported msgspec types. Takes
        the unsupported object and should return a supported object, or raise a
        ``NotImplementedError`` if unsupported.
    decimal_format : {'string', 'number'} or callable, optional
        The format to use for encoding `decimal.Decimal` objects.
    uuid_format : {'canonical', 'hex'}, optional
        The format to use for encoding `uuid.UUID` objects.
    order : {None, 'deterministic', 'sorted'}, optional
        The ordering to use when encoding unordered compound types."""

    __slots__ = ()
    _uuid_formats = ("canonical", "hex")
    _uuid_text = "'canonical' or 'hex'"

    def _writer(self):
        return _json_writer(self._hook, self._decimal, self._uuid, self._order)

    def encode_lines(self, items, /):
        """Encode an iterable of items as newline-delimited JSON, one item per line."""
        out = self._writer()
        for item in items if type(items) is list else iter(items):
            out.write(item)
            out.parts.append("\n")
        return out.finish()


JSONEncoder.__name__ = JSONEncoder.__qualname__ = "Encoder"
JSONEncoder.__module__ = "msgspec.json"


def _check_encode(enc_hook, kwargs):
    if kwargs:
        raise TypeError("Extra keyword arguments provided")
    if enc_hook is not None and not callable(enc_hook):
        raise TypeError("enc_hook must be callable")


def json_encode(obj, /, *, enc_hook=None, order=None, **kwargs):
    """Serialize an object as JSON.

    Parameters
    ----------
    obj : Any
        The object to serialize.
    enc_hook : callable, optional
        A callable to call for objects that aren't supported msgspec types. Takes
        the unsupported object and should return a supported object, or raise a
        ``NotImplementedError`` if unsupported.
    order : {None, 'deterministic', 'sorted'}, optional
        The ordering to use when encoding unordered compound types.

    Returns
    -------
    data : bytes
        The serialized object."""
    _check_encode(enc_hook, kwargs)
    return _json_writer(enc_hook, "string", "canonical", _parse_order(order)).run(obj)


class _MsgpackWriter:
    """The state of one MessagePack encoding."""

    __slots__ = ("parts", "hook", "decimal", "uuid", "order", "in_decimal")

    def run(self, obj):
        self.write(obj)
        return b"".join(self.parts)

    def finish(self):
        return b"".join(self.parts)

    def write(self, obj):
        t = type(obj)
        if t is str:
            self.string(obj)
        elif t is int:
            self.integer(obj)
        elif obj is None:
            self.parts.append(b"\xc0")
        elif obj is True:
            self.parts.append(b"\xc3")
        elif obj is False:
            self.parts.append(b"\xc2")
        elif t is float:
            self.parts.append(_pack(">Bd", 0xcb, obj))
        elif t is list:
            self.sequence(obj, len(obj), "list")
        elif t is dict:
            self.mapping(obj)
        elif isinstance(t, StructMeta):
            self.struct(obj, t)
        else:
            self.uncommon(obj, t)

    def string(self, obj):
        data = obj.encode("utf-8")
        n = len(data)
        if n < 32:
            self.parts.append(_BYTE[0xa0 | n])
        elif n < 0x100:
            self.parts.append(_pack(">BB", 0xd9, n))
        elif n < 0x10000:
            self.parts.append(_pack(">BH", 0xda, n))
        elif n < 0x100000000:
            self.parts.append(_pack(">BI", 0xdb, n))
        else:
            raise EncodeError("Can't encode strings longer than 2**32 - 1")
        self.parts.append(data)

    def integer(self, x):
        if x < 0:
            if x >= -32:
                out = _BYTE[x & 0xff]
            elif x >= -0x80:
                out = _pack(">Bb", 0xd0, x)
            elif x >= -0x8000:
                out = _pack(">Bh", 0xd1, x)
            elif x >= -0x80000000:
                out = _pack(">Bi", 0xd2, x)
            elif x >= _I64_MIN:
                out = _pack(">Bq", 0xd3, x)
            else:
                raise OverflowError("can't serialize ints < -2**63 or > 2**64 - 1")
        elif x < 0x80:
            out = _BYTE[x]
        elif x < 0x100:
            out = _pack(">BB", 0xcc, x)
        elif x < 0x10000:
            out = _pack(">BH", 0xcd, x)
        elif x < 0x100000000:
            out = _pack(">BI", 0xce, x)
        elif x <= _U64_MAX:
            out = _pack(">BQ", 0xcf, x)
        else:
            raise OverflowError("can't serialize ints < -2**63 or > 2**64 - 1")
        self.parts.append(out)

    def binary(self, data):
        n = len(data)
        if n < 0x100:
            self.parts.append(_pack(">BB", 0xc4, n))
        elif n < 0x10000:
            self.parts.append(_pack(">BH", 0xc5, n))
        elif n < 0x100000000:
            self.parts.append(_pack(">BI", 0xc6, n))
        else:
            raise EncodeError("Can't encode bytes-like objects longer than 2**32 - 1")
        self.parts.append(data)

    def sequence(self, obj, n, kind):
        if n < 16:
            self.parts.append(_BYTE[0x90 | n])
        elif n < 0x10000:
            self.parts.append(_pack(">BH", 0xdc, n))
        elif n < 0x100000000:
            self.parts.append(_pack(">BI", 0xdd, n))
        else:
            raise EncodeError(f"Can't encode {kind} longer than 2**32 - 1")
        for item in obj:
            self.write(item)

    def map_header(self, n, kind, room=0):
        # `room`: the size that chose how wide the number is
        if room < n:
            room = n
        if room < 16:
            self.parts.append(_BYTE[0x80 | n])
        elif room < 0x10000:
            self.parts.append(_pack(">BH", 0xde, n))
        elif room < 0x100000000:
            self.parts.append(_pack(">BI", 0xdf, n))
        else:
            raise EncodeError(f"Can't encode {kind} longer than 2**32 - 1")

    def mapping(self, obj):
        if not obj:
            self.parts.append(b"\x80")
            return
        if self.order:
            items = _sorted_dict_items(obj)
            return self.items(items, "dicts")
        self.map_header(len(obj), "dicts")
        for key, val in dict.items(obj):
            if isinstance(key, str):
                self.string(key)
            else:
                self.write(key)
            self.write(val)

    def items(self, items, kind, room=0):
        self.map_header(len(items), kind, room)
        for key, val in items:
            self.string(key)
            self.write(val)

    def struct(self, obj, t):
        st = t.__dict__["__msgspec_struct__"]
        if st.array_like:
            vals = _field_values(obj, st)
            if st.tag_value is not None:
                vals.insert(0, st.tag_value)
            self.sequence(vals, len(vals), "structs")
            return
        items = _struct_items(obj, st)
        if self.order < 0:
            items.sort(key=_first)
            return self.items(items, "dicts")
        self.items(items, "structs", len(st.fields) + (st.tag_value is not None))

    def uncommon(self, obj, t):
        parts = self.parts
        if isinstance(obj, list):
            self.sequence(list.__iter__(obj), list.__len__(obj), "list")
        elif isinstance(obj, dict):
            self.mapping(obj)
        elif t is bytes:
            self.binary(obj)
        elif t is bytearray:
            self.binary(bytes(obj))
        elif t is memoryview:
            self.binary(_contiguous(obj))
        elif isinstance(obj, tuple):
            self.sequence(tuple.__iter__(obj), tuple.__len__(obj), "tuples")
        elif t is _datetime:
            self.timestamp(obj)
        elif t is _date:
            self.string(_date_text(obj))
        elif t is _time:
            self.string(_time_text(obj, None))
        elif t is _timedelta:
            self.string(_timedelta_text(obj))
        elif t is Ext:
            self.ext(obj)
        elif t is Raw:
            parts.append(bytes(obj._data))
        elif isinstance(t, _EnumMeta):
            if isinstance(obj, int):
                self.integer(int(obj))
            elif isinstance(obj, str):
                self.string(obj)
            else:
                self.write(obj._value_)
        elif t is _Decimal:
            if self.decimal == "string":
                self.string(str(obj))
            elif self.decimal == "number":
                parts.append(_pack(">Bd", 0xcb, float(obj)))
            else:
                if self.in_decimal:
                    _decimal_recursion()
                temp = self.decimal(obj)
                self.in_decimal = True
                self.write(temp)
                self.in_decimal = False
        elif isinstance(obj, _UUID):
            if self.uuid == "bytes":
                self.binary(_uuid_int(obj).to_bytes(16, "big"))
            else:
                self.string(_uuid_text(obj, self.uuid == "canonical"))
        elif isinstance(obj, (set, frozenset)):
            self.sequence(sorted(obj) if self.order else obj, len(obj), "set")
        else:
            if not isinstance(obj, type):
                fields = _dataclass_fields(t, obj)
                if fields is not None:
                    items = _dataclass_items(obj, fields)
                    if self.order < 0:
                        items.sort(key=_first)
                        return self.items(items, "dicts")
                    return self.items(items, "objects", len(fields))
                if "__attrs_attrs__" in t.__dict__:
                    items = _object_items(obj)
                    if self.order < 0:
                        items.sort(key=_first)
                        return self.items(items, "dicts")
                    return self.items(items, "objects", _object_room(obj))
            if self.hook is None:
                _unsupported(t)
            self.write(self.hook(obj))

    def timestamp(self, obj):
        if obj.tzinfo is None:
            return self.string(_datetime_text(obj))
        if obj.tzinfo is not _utc:
            obj = _datetime.astimezone(obj, _utc)
        secs = ((obj.toordinal() - 719163) * 86400 + obj.hour * 3600
                + obj.minute * 60 + obj.second)
        nanos = obj.microsecond * 1000
        if secs >> 34 == 0:
            if nanos == 0 and secs < 0x100000000:
                out = _pack(">BbI", 0xd6, -1, secs)
            else:
                out = _pack(">BbQ", 0xd7, -1, nanos << 34 | secs)
        else:
            out = _pack(">BBbIq", 0xc7, 12, -1, nanos, secs)
        self.parts.append(out)

    def ext(self, obj):
        data = obj._data
        if type(data) is not bytes:
            data = _contiguous(memoryview(data))
        n = len(data)
        code = obj._code
        fixed = _FIXEXT.get(n)
        if fixed is not None:
            head = _pack(">Bb", fixed, code)
        elif n < 0x100:
            head = _pack(">BBb", 0xc7, n, code)
        elif n < 0x10000:
            head = _pack(">BHb", 0xc8, n, code)
        elif n < 0x100000000:
            head = _pack(">BIb", 0xc9, n, code)
        else:
            raise EncodeError("Can't encode Ext objects with data longer than 2**32 - 1")
        self.parts.append(head)
        self.parts.append(data)


_pack = _struct.pack
_BYTE = tuple([bytes([_i]) for _i in range(256)])
_FIXEXT = {1: 0xd4, 2: 0xd5, 4: 0xd6, 8: 0xd7, 16: 0xd8}


def _object_room(obj):
    out = len(getattr(obj, "__dict__", None) or ())
    for t in type(obj).__mro__:
        slots = t.__dict__.get("__slots__", ())
        out += 1 if isinstance(slots, str) else len(
            [s for s in slots if s not in ("__dict__", "__weakref__")])
    return out


def _msgpack_writer(hook, decimal, uuid, order):
    out = _new(_MsgpackWriter)
    out.parts = []
    out.hook = hook
    out.decimal = decimal
    out.uuid = uuid
    out.order = order
    out.in_decimal = False
    return out


class MsgpackEncoder(_Encoder):
    """A MessagePack encoder.

    Parameters
    ----------
    enc_hook : callable, optional
        A callable to call for objects that aren't supported msgspec types. Takes
        the unsupported object and should return a supported object, or raise a
        ``NotImplementedError`` if unsupported.
    decimal_format : {'string', 'number'} or callable, optional
        The format to use for encoding `decimal.Decimal` objects.
    uuid_format : {'canonical', 'hex', 'bytes'}, optional
        The format to use for encoding `uuid.UUID` objects.
    order : {None, 'deterministic', 'sorted'}, optional
        The ordering to use when encoding unordered compound types."""

    __slots__ = ()
    _uuid_formats = ("canonical", "hex", "bytes")
    _uuid_text = "'canonical', 'hex', or 'bytes'"

    def _writer(self):
        return _msgpack_writer(self._hook, self._decimal, self._uuid, self._order)


MsgpackEncoder.__name__ = MsgpackEncoder.__qualname__ = "Encoder"
MsgpackEncoder.__module__ = "msgspec.msgpack"


def msgpack_encode(obj, /, *, enc_hook=None, order=None, **kwargs):
    """Serialize an object as MessagePack.

    Parameters
    ----------
    obj : Any
        The object to serialize.
    enc_hook : callable, optional
        A callable to call for objects that aren't supported msgspec types. Takes
        the unsupported object and should return a supported object, or raise a
        ``NotImplementedError`` if unsupported.
    order : {None, 'deterministic', 'sorted'}, optional
        The ordering to use when encoding unordered compound types.

    Returns
    -------
    data : bytes
        The serialized object."""
    _check_encode(enc_hook, kwargs)
    return _msgpack_writer(enc_hook, "string", "canonical", _parse_order(order)).run(obj)


# ---- to_builtins

_BUILTINS = (bytes, bytearray, memoryview, _datetime, _date, _time, _timedelta, _UUID,
             _Decimal)


def _builtin_types(types, custom):
    if types is None:
        return ()
    try:
        out = tuple(types)
    except TypeError:
        raise TypeError("builtin_types must be an iterable of types") from None
    for t in out:
        if t in _BUILTINS:
            continue
        if not isinstance(t, type):
            raise TypeError("builtin_types must be an iterable of types")
        if not custom:
            raise TypeError(f"Cannot treat {t!r} as a builtin type")
    return out


class _ToBuiltins:
    __slots__ = ("hook", "str_keys", "order", "types")

    def convert(self, obj, is_key):
        t = type(obj)
        if obj is None or t is str or t is int or t is bool or t is float:
            return obj
        types = () if is_key and self.str_keys else self.types
        if t in _BUILTINS and t in types:
            return obj
        if t is bytes or t is bytearray:
            return _base64(obj)
        if t is memoryview:
            return _base64(_contiguous(obj))
        if t is _datetime:
            return _datetime_text(obj)
        if t is _date:
            return _date_text(obj)
        if t is _time:
            return _time_text(obj, None)
        if t is _timedelta:
            return _timedelta_text(obj)
        if t is _Decimal:
            return str(obj)
        if isinstance(obj, list):
            return [self.convert(item, False) for item in obj]
        if isinstance(obj, tuple):
            return tuple([self.convert(item, is_key) for item in obj])
        if isinstance(obj, dict):
            return self.mapping(obj)
        if isinstance(t, StructMeta):
            return self.struct(obj, t, is_key)
        if isinstance(t, _EnumMeta):
            return obj._value_
        if is_key and isinstance(obj, str):
            return str(obj)
        if isinstance(obj, _UUID):
            return obj if _UUID in types else _uuid_text(obj)
        if isinstance(obj, (set, frozenset)):
            out = [self.convert(item, is_key)
                   for item in (sorted(obj) if self.order else obj)]
            return tuple(out) if is_key else out
        if not isinstance(obj, type):
            fields = _dataclass_fields(t, obj)
            if fields is not None:
                return self.pairs(_dataclass_items(obj, fields))
            if "__attrs_attrs__" in t.__dict__:
                return self.pairs(_object_items(obj))
        if t in self.types:
            return obj
        if self.hook is None:
            _unsupported(t)
        return self.convert(self.hook(obj), is_key)

    def pairs(self, items):
        out = {}
        for key, val in items:
            out[key] = self.convert(val, False)
        return _sorted_dict(out) if self.order < 0 else out

    def mapping(self, obj):
        out = {}
        for key, val in dict.items(obj):
            key = self.convert(key, True)
            if self.str_keys and type(key) is not str:
                if type(key) is not int and type(key) is not float:
                    raise TypeError("Only dicts with str-like or number-like keys are "
                                    "supported")
                key = str(key)
            out[key] = self.convert(val, False)
        return _sorted_dict(out) if self.order else out

    def struct(self, obj, t, is_key):
        st = t.__dict__["__msgspec_struct__"]
        if st.array_like:
            out = [self.convert(val, is_key) for val in _field_values(obj, st)]
            if st.tag_value is not None:
                out.insert(0, st.tag_value)
            return tuple(out) if is_key else out
        return self.pairs(_struct_items(obj, st))


def _sorted_dict(d):
    return {key: d[key] for key in sorted(d)}


def to_builtins(obj, *, str_keys=False, builtin_types=None, enc_hook=None, order=None):
    """Convert a complex object to one composed only of simpler builtin types
    commonly supported by Python serialization libraries.

    Parameters
    ----------
    obj: Any
        The object to convert.
    builtin_types: Iterable[type], optional
        Useful for wrapping other serialization protocols. An iterable of types to
        treat as additional builtin types. These types will be passed through
        unchanged.
    str_keys: bool, optional
        Whether to convert all object keys to strings. Default is False.
    enc_hook : callable, optional
        A callable to call for objects that aren't supported msgspec types. Takes
        the unsupported object and should return a supported object, or raise a
        ``NotImplementedError`` if unsupported.
    order : {None, 'deterministic', 'sorted'}, optional
        The ordering to use when encoding unordered compound types.

    Returns
    -------
    Any
        The converted object."""
    out = _new(_ToBuiltins)
    if enc_hook is not None and not callable(enc_hook):
        raise TypeError("enc_hook must be callable")
    out.hook = enc_hook
    out.str_keys = bool(str_keys)
    out.types = _builtin_types(builtin_types, True)
    out.order = _parse_order(order)
    return out.convert(obj, False)


# ---- What all the decoders share

_CUSTOMS = _CUSTOM | _CUSTOM_GENERIC
_EPOCH = _datetime(1970, 1, 1, tzinfo=_utc)
_NOT_PARSED = object()
_UNFILLED = object()
_ANY_NODE = _node(_ANY)
_NUMBER = _re.compile(r"(-?(?:0|[1-9][0-9]*))(\.[0-9]+)?([eE][+-]?[0-9]+)?")
_DATE_TEXT = _re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_TIME_TEXT = _re.compile(
    r"([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]+))?(Z|z|[+-][0-9]{2}:?[0-9]{2})?")
_UUID_TEXT = _re.compile(
    "[0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    "[0-9a-fA-F]{12}")
_BASE64_TEXT = _re.compile("[A-Za-z0-9+/]*")
_MAX_SECONDS = 86399999999999
_MIN_SECONDS = -86399999913600
_PARSED = (_ANY_INT | _FLOAT | _DECIMAL)
_PARSED_LAX = _PARSED | _DATETIME | _TIMEDELTA


def _truncated():
    raise DecodeError("Input data was truncated")


def _decode_custom(obj, hook, node, path):
    if obj is None and node.types & _NONE:
        return obj
    if hook is not None:
        try:
            obj = hook(node.custom, obj)
        except Exception as exc:
            new = _wrapped(exc, path)
            if new is exc:
                raise
            raise new
    cls = node.custom_cls
    if not isinstance(obj, cls):
        raise ValidationError(f"Expected `{_tp_name(cls)}`, got "
                              f"`{_tp_name(type(obj))}`{_suffix(path)}")
    return obj


def _call_wrapped(func, arg, path):
    try:
        return func(arg)
    except Exception as exc:
        new = _wrapped(exc, path)
        if new is exc:
            raise
        raise new


def _check_int(x, node, path):
    c = node.int_min
    if c is not None and x < c:
        _fail(f"Expected `int` >= {c}", path)
    c = node.int_max
    if c is not None and x > c:
        _fail(f"Expected `int` <= {c}", path)
    c = node.int_multiple
    if c is not None and x % c:
        _fail(f"Expected `int` that's a multiple of {c}", path)
    return x


def _check_float(x, node, path):
    c = node.float_min
    if c is not None:
        if node.float_gt:
            if not x > c:
                _fail(f"Expected `float` > {c!r}", path)
        elif not x >= c:
            _fail(f"Expected `float` >= {c!r}", path)
    c = node.float_max
    if c is not None:
        if node.float_lt:
            if not x < c:
                _fail(f"Expected `float` < {c!r}", path)
        elif not x <= c:
            _fail(f"Expected `float` <= {c!r}", path)
    c = node.float_multiple
    if c is not None and x != 0:
        if not _math.isfinite(x) or _math.fmod(x, c) != 0:
            _fail(f"Expected `float` that's a multiple of {c!r}", path)
    return x


def _check_str(s, node, path):
    c = node.str_min
    if c is not None and len(s) < c:
        _fail(f"Expected `str` of length >= {c}", path)
    c = node.str_max
    if c is not None and len(s) > c:
        _fail(f"Expected `str` of length <= {c}", path)
    regex = node.regex
    if regex is not None and regex.search(s) is None:
        _fail(f"Expected `str` matching regex {regex.pattern!r}", path)
    return s


def _check_size(size, low, high, what, path):
    if low is not None and size < low:
        _fail(f"Expected `{what}` of length >= {low}", path)
    if high is not None and size > high:
        _fail(f"Expected `{what}` of length <= {high}", path)


def _check_tz(tz, node, path):
    types = node.types
    if types & _C_TZ:
        what = "time" if types & _TIME else "datetime"
        if tz is None:
            if types & _TZ_AWARE:
                _fail(f"Expected `{what}` with a timezone component", path)
        elif types & _TZ_NAIVE:
            _fail(f"Expected `{what}` with no timezone component", path)


def _from_epoch(secs, nanos, node, path):
    micros = (nanos + 500) // 1000
    if micros == 1000000:
        micros = 0
        secs += 1
    if not -62135596800 <= secs <= 253402300799:
        _fail("Timestamp is out of range ", path)
    _check_tz(_utc, node, path)
    return _EPOCH + _timedelta(0, secs, micros)


def _datetime_from_float(x, node, path):
    if not _math.isfinite(x):
        _fail("Invalid epoch timestamp", path)
    secs = _math.trunc(x)
    nanos = int(1000000000 * (x - secs))
    if nanos and x < 0:
        secs -= 1
        nanos += 1000000000
    return _from_epoch(secs, nanos, node, path)


def _timedelta_from_int(x, path):
    if not _MIN_SECONDS <= x <= _MAX_SECONDS:
        _fail("Duration is out of range", path)
    return _timedelta(0, x)


def _timedelta_from_float(x, path):
    if not _MIN_SECONDS <= x <= _MAX_SECONDS:
        _fail("Duration is out of range", path)
    secs = _math.trunc(x)
    micros = 1000000 * (x - secs)
    micros = int(micros + 0.5) if micros >= 0 else -int(0.5 - micros)
    return _timedelta(0, secs, micros)


def _parse_date(s, path):
    m = _DATE_TEXT.fullmatch(s)
    if m is not None:
        try:
            return _date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            pass
    raise ValidationError("Invalid RFC3339 encoded date" + _suffix(path))


_zones = {}


def _parse_offset(text):
    """The time zone written after a time, or _NOT_PARSED if it is wrong."""
    if text is None:
        return None
    if text == "Z" or text == "z":
        return _utc
    hours = int(text[1:3])
    minutes = int(text[-2:])
    if hours > 23 or minutes > 59:
        return _NOT_PARSED
    minutes += hours * 60
    if minutes == 0:
        return _utc
    if text[0] == "-":
        minutes = -minutes
    out = _zones.get(minutes)
    if out is None:
        out = _zones[minutes] = _dt.timezone(_timedelta(0, 0, 0, 0, minutes))
    return out


def _parse_time(s, node, path):
    m = _TIME_TEXT.fullmatch(s)
    if m is not None:
        hour = int(m[1])
        minute = int(m[2])
        second = int(m[3])
        tz = _parse_offset(m[5])
        if hour <= 23 and minute <= 59 and second <= 59 and tz is not _NOT_PARSED:
            micros = 0
            digits = m[4]
            if digits is not None:
                micros = int(digits[:6].ljust(6, "0"))
                if len(digits) > 6 and digits[6] >= "5":
                    micros += 1
                    if micros == 1000000:
                        micros = 0
                        second += 1
                        if second == 60:
                            second = 0
                            minute += 1
                            if minute == 60:
                                minute = 0
                                hour = 0 if hour == 23 else hour + 1
            _check_tz(tz, node, path)
            return _time(hour, minute, second, micros, tz)
    raise ValidationError("Invalid RFC3339 encoded time" + _suffix(path))


def _parse_datetime(s, node, path):
    if len(s) >= 19 and s[10] in "Tt ":
        day = _DATE_TEXT.fullmatch(s, 0, 10)
        m = _TIME_TEXT.fullmatch(s, 11)
        if day is not None and m is not None:
            tz = _parse_offset(m[5])
            if tz is not _NOT_PARSED:
                micros = 0
                extra = False
                digits = m[4]
                if digits is not None:
                    micros = int(digits[:6].ljust(6, "0"))
                    extra = len(digits) > 6 and digits[6] >= "5"
                try:
                    out = _datetime(int(day[1]), int(day[2]), int(day[3]), int(m[1]),
                                    int(m[2]), int(m[3]), micros, tz)
                    if extra:
                        out += _timedelta(0, 0, 1)
                except (ValueError, OverflowError):
                    pass
                else:
                    _check_tz(tz, node, path)
                    return out
    raise ValidationError("Invalid RFC3339 encoded datetime" + _suffix(path))


_DURATION_UNITS = {"D": (0, 1, 86400), "H": (2, 3, 3600), "M": (2, 4, 60),
                   "S": (2, 5, 1)}


def _parse_timedelta(s, path):
    """An ISO 8601 duration, with days, hours, minutes and seconds only."""
    pos = 0
    end = len(s)
    negative = False
    if s[:1] == "-":
        negative = True
        pos = 1
    elif s[:1] == "+":
        pos = 1
    bad = "Invalid ISO8601 duration"
    if pos + 1 >= end or s[pos] not in "Pp":
        _fail(bad, path)
    pos += 1
    secs = 0
    micros = 0
    state = 0           # the last unit read: 1 D, 2 T, 3 H, 4 M, 5 S
    while True:
        if pos == end:
            _fail(bad, path)
        if s[pos] in "Tt":
            if state >= 2:
                _fail(bad, path)
            state = 2
            pos += 1
            continue
        start = pos
        while pos < end and "0" <= s[pos] <= "9":
            pos += 1
            if pos - start > 1 and (
                    pos - start > 20 and s[start:pos].strip("0")
                    or int(s[start:pos]) > _MAX_SECONDS):
                _fail("Duration is out of range", path)
        if pos == start or pos == end:
            _fail(bad, path)
        x = int(s[start:pos])
        frac = None
        if s[pos] == ".":
            pos += 1
            start = pos
            while pos < end and "0" <= s[pos] <= "9":
                pos += 1
            if pos == start or pos == end:
                _fail(bad, path)
            frac = s[start:min(pos, start + 11)]
        unit = s[pos].upper()
        pos += 1
        if unit in "WY" or (unit == "M" and state < 2):
            _fail("Only units 'D', 'H', 'M', and 'S' are supported when parsing "
                  "ISO8601 durations", path)
        rule = _DURATION_UNITS.get(unit)
        if rule is None or state < rule[0] or state >= rule[1]:
            _fail(bad, path)
        state = rule[1]
        scale = rule[2]
        secs += scale * x
        if frac is not None:
            den = 10 ** len(frac)
            whole, rest = divmod(int(frac) * scale, den)
            micros = (2000000 * rest + den) // (2 * den)
            if micros >= 1000000:
                whole += 1
                micros -= 1000000
            secs += whole
        if secs > _MAX_SECONDS:
            _fail("Duration is out of range", path)
        if pos == end:
            break
        if frac is not None:
            _fail(bad, path)
    if negative:
        secs = -secs
        if micros:
            micros = 1000000 - micros
            secs -= 1
        if secs < _MIN_SECONDS:
            _fail("Duration is out of range", path)
    return _timedelta(0, secs, micros)


def _parse_uuid(s, path):
    if _UUID_TEXT.fullmatch(s) is None:
        _fail("Invalid UUID", path)
    return _UUID(int=int(s.replace("-", ""), 16))


def _uuid_from_bytes(data, path):
    if len(data) != 16:
        _fail("Invalid UUID bytes", path)
    return _UUID(int=int.from_bytes(data, "big"))


def _parse_decimal(s, path):
    try:
        return _Decimal(s)
    except Exception:
        pass
    raise ValidationError("Invalid decimal string" + _suffix(path))


def _decimal_from_float(x):
    return _Decimal(_float_text(x) if _math.isfinite(x) else x)


def _parse_base64(s, node, path):
    size = len(s)
    if size % 4 == 0:
        npad = 0
        if size:
            npad = (s[-1] == "=") + (s[-2] == "=")
        _check_size(size // 4 * 3 - npad, node.bytes_min, node.bytes_max, "bytes", path)
        body = s[:size - npad]
        if _BASE64_TEXT.fullmatch(body) is not None:
            data = binascii.a2b_base64(body + "=" * npad)
            if node.types & _BYTES:
                return data
            return bytearray(data) if node.types & _BYTEARRAY else memoryview(data)
    raise ValidationError("Invalid base64 encoded string" + _suffix(path))


def _post_int(x, node, path, strict, got):
    """An integer has been read: what is it for this type?"""
    types = node.types
    if types & (_ANY | _INT):
        return _check_int(x, node, path) if types & _C_INT else x
    if types & (_INTENUM | _INTLITERAL):
        return _enum_value(node.ints, x, path)
    if types & _FLOAT:
        x = float(x)
        return _check_float(x, node, path) if types & _C_FLOAT else x
    if types & _DECIMAL:
        return _Decimal(x)
    if not strict:
        if types & _BOOL and (x == 0 or x == 1):
            return x == 1
        if types & _DATETIME:
            return _from_epoch(x, 0, node, path)
        if types & _TIMEDELTA:
            return _timedelta_from_int(x, path)
    _wrong_type(got, node, path)


def _post_float(x, node, path, strict, got):
    types = node.types
    if types & (_ANY | _FLOAT):
        return _check_float(x, node, path) if types & _C_FLOAT else x
    if not strict:
        if types & _INT and x.is_integer() and -2.0 ** 53 <= x <= 2.0 ** 53:
            return _post_int(int(x), node, path, strict, got)
        if types & _DATETIME:
            return _datetime_from_float(x, node, path)
        if types & _TIMEDELTA:
            return _timedelta_from_float(x, path)
    _wrong_type(got, node, path)


def _post_bool(x, node, path):
    types = node.types
    if types & (_ANY | _BOOL) or types & (_BOOL_TRUE if x else _BOOL_FALSE):
        return x
    if types & (_BOOL_TRUE | _BOOL_FALSE):
        _fail(f"Invalid enum value {x}", path)
    _wrong_type("bool", node, path)


def _parse_number(m, node, path, strict, from_str, float_hook):
    """The value of a number that _NUMBER has matched."""
    s = m.group()
    types = node.types
    if m.end(1) == m.end():
        if len(s) > 4300:
            if types & (_ANY | _INT):
                _fail("Integer value out of range", path)
        else:
            try:
                x = int(s)
            except ValueError:
                # Longer than sys.set_int_max_str_digits() allows
                _fail("Integer value out of range", path)
            if types & (_ANY | _INT) or _I64_MIN <= x <= _U64_MAX:
                return _post_int(x, node, path, strict, "str" if from_str else "int")
    if types & _DECIMAL and not types & (_ANY | _FLOAT):
        return _parse_decimal(s, path)
    if float_hook is not None and types & _ANY:
        return _call_wrapped(float_hook, s, path)
    x = float(s)
    if _math.isinf(x):
        _fail("Number out of range", path)
    return _post_float(x, node, path, strict, "str" if from_str else "float")


def _maybe_number(s, node, path, strict):
    m = _NUMBER.fullmatch(s)
    if m is not None:
        return _parse_number(m, node, path, strict, True, None)
    word = s[1:] if s[:1] == "-" else s
    if len(word) in (3, 8) and word.lower() in ("nan", "inf", "infinity"):
        if node.types & _DECIMAL and not node.types & (_ANY | _FLOAT):
            return _parse_decimal(s, path)
        return _post_float(float(s), node, path, strict, "str")
    return _NOT_PARSED


def _parse_lax(s, node, path):
    """With strict=False a string may hold a value of another type."""
    types = node.types
    if types & (_PARSED_LAX | _BOOL):
        out = _maybe_number(s, node, path, False)
        if out is not _NOT_PARSED:
            return out
    if len(s) in (4, 5) and s.isascii():
        word = s.lower()
        if types & _BOOL:
            if word == "true":
                return True
            if word == "false":
                return False
        if types & _NONE and word == "null":
            return None
    return _NOT_PARSED


def _parse_str(s, types, node, path):
    """A string where a type that is written as a string is expected."""
    if types & (_ENUM | _STRLITERAL):
        return _enum_value(node.strs, s, path)
    if types & _DATETIME:
        return _parse_datetime(s, node, path)
    if types & _DATE:
        return _parse_date(s, path)
    if types & _TIME:
        return _parse_time(s, node, path)
    if types & _TIMEDELTA:
        return _parse_timedelta(s, path)
    if types & _UUID_T:
        return _parse_uuid(s, path)
    if types & _DECIMAL:
        return _parse_decimal(s, path)
    if types & _ANY_BYTES:
        return _parse_base64(s, node, path)
    _wrong_type("str", node, path)


def _alloc(cls):
    try:
        return _new(cls)
    except TypeError:
        return cls.__new__(cls)


def _finish_struct(info, vals, path):
    """An object of the struct type, with the defaults where a value is missing."""
    st = info.st
    out = _new(info.cls)
    fields = st.fields
    i = 0
    for val in vals:
        if val is _UNFILLED:
            npos = st.npos
            val = st.defaults[i - npos] if i >= npos else NODEFAULT
            if val is NODEFAULT:
                _missing_field(info.keys[i], path)
            if type(val) is Factory:
                val = val.factory()
        _set(out, fields[i], val)
        i += 1
    if st.post_init is not None:
        _call_wrapped(st.post_init, out, path)
    return out


def _start_dataclass(info):
    out = _alloc(info.cls)
    if info.pre_init is not None:
        info.pre_init(out)
    return out


def _dataclass_default(info, i, path):
    if i < info.nrequired:
        _missing_field(info.keys[i], path)
    val = info.defaults[i - info.nrequired]
    return val() if info.factories[i] else val


def _finish_dataclass(info, out, path):
    i = 0
    for name in info.keys:
        if not hasattr(out, name):
            _set(out, name, _dataclass_default(info, i, path))
        i += 1
    if info.post_init is not None:
        _call_wrapped(info.post_init, out, path)
    return out


def _check_typeddict(info):
    if info.nrequired < 0:
        raise TypeError("TypedDict type is incomplete: a recursively referenced type "
                        "failed to initialize")


def _finish_typeddict(info, out, path):
    for key in info.required:
        if key not in out:
            _missing_field(key, path)
    return out


def _tuple_size(size, info, path, got=True):
    """Is the number of values right for this NamedTuple?"""
    nfields = len(info.keys)
    if info.nrequired <= size <= nfields:
        return
    text = f"Expected `array` of length {info.nrequired}"
    if info.nrequired != nfields:
        text += f" to {nfields}"
    if got:
        text += f", got {size}"
    _fail(text, path)


def _make_tuple(info, vals):
    n = len(info.keys)
    if len(vals) < n:
        vals.extend(info.defaults[len(vals) - info.nrequired:])
    return tuple.__new__(info.cls, vals)


def _known_tag(tag, lookup, path):
    info = lookup.table.get(tag)
    if info is None:
        _fail(f"Invalid value {tag!r}" if type(tag) is int else f"Invalid value '{tag}'",
              path)
    return info


def _same_tag(tag, expected, path):
    if tag != expected:
        _fail(f"Invalid value {tag!r}" if type(tag) is int else f"Invalid value '{tag}'",
              path)


def _check_hook(hook, name):
    if hook is not None and not callable(hook):
        raise TypeError(f"{name} must be callable")
    return hook


def _message(data):
    """The bytes of a message that is not a str."""
    if type(data) is bytes:
        return data
    try:
        view = memoryview(data)
    except TypeError:
        raise TypeError("a bytes-like object is required, not "
                        f"'{_tp_name(type(data))}'") from None
    return _contiguous(view)


# ---- JSON decoder

_STR_PART = _re.compile('[^"\\\\\x00-\x1f]*')
_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r",
            "t": "\t"}


_LONE = _re.compile(r"\\u[dD][89a-fA-F]")


class _NotPlain(Exception):
    pass


def _plain_float(s):
    x = float(s)
    if _math.isinf(x):
        raise _NotPlain
    return x


def _no_constant(s):
    raise _NotPlain


# The reader of the standard library, for values that may be anything: whatever it
# doesn't take, or takes and msgspec does not, is read again by _JsonReader
_scan_plain = _json_decoder.JSONDecoder(parse_float=_plain_float,
                                        parse_constant=_no_constant).scan_once


class _JsonReader:
    """The state of the reading of one JSON message."""

    __slots__ = ("owner", "data", "text", "pos", "end", "dirty", "plain", "strict", "hook",
                 "float_hook")

    def start(self, data):
        self.owner = data
        self.data = None
        self.dirty = False
        if type(data) is str:
            if not data.isascii():
                self.data = data.encode("utf-8")
            self.text = data
        else:
            data = _message(data)
            self.data = data
            try:
                self.text = data.decode("utf-8")
            except UnicodeDecodeError:
                # It's an error only if one of the values asked for has it
                self.text = data.decode("utf-8", "surrogateescape")
                self.dirty = True
        self.pos = 0
        self.end = len(self.text)
        self.plain = (self.float_hook is None and not self.dirty
                      and ("\\u" not in self.text or _LONE.search(self.text) is None))

    def offset(self, pos):
        """Where in the bytes the character `pos` is."""
        if self.data is None or len(self.data) == self.end:
            return pos
        return len(self.text[:pos].encode("utf-8", "surrogateescape"))

    def bad(self, text):
        raise DecodeError(f"JSON is malformed: {text} (byte {self.offset(self.pos)})")

    def clean(self, s):
        if self.dirty and not s.isascii():
            try:
                s.encode("utf-8")
            except UnicodeEncodeError:
                raise DecodeError("Invalid UTF-8 encoded string") from None
        return s

    def finish(self):
        pos = self.pos
        text = self.text
        end = self.end
        while pos < end:
            c = text[pos]
            pos += 1
            if c not in " \n\t\r":
                self.pos = pos
                self.bad("trailing characters")

    def peek(self):
        pos = self.pos
        text = self.text
        end = self.end
        while pos < end:
            c = text[pos]
            if c > " " or c not in " \n\r\t":
                self.pos = pos
                return c
            pos += 1
        self.pos = pos
        _truncated()

    def more_items(self, first):
        c = self.peek()
        if c == "]":
            self.pos += 1
            return False
        if not first:
            if c != ",":
                self.bad("expected ',' or ']'")
            self.pos += 1
            if self.peek() == "]":
                self.bad("trailing comma in array")
        return True

    def more_fields(self, first, message="object keys must be strings"):
        c = self.peek()
        if c == "}":
            self.pos += 1
            return False
        if not first:
            if c != ",":
                self.bad("expected ',' or '}'")
            self.pos += 1
            c = self.peek()
            if c == "}":
                self.bad("trailing comma in object")
        if c != '"':
            self.bad(message)
        return True

    def colon(self):
        if self.peek() != ":":
            self.bad("expected ':'")
        self.pos += 1

    def word(self, word):
        """null, true or false: the first character is right."""
        pos = self.pos
        n = len(word)
        if self.text[pos:pos + n] == word:
            self.pos = pos + n
            return
        if self.end - pos < n:
            _truncated()
        self.pos = pos + n
        self.bad("invalid character")

    def string(self):
        """The text of a string; self.pos is at its first quote."""
        start = self.pos + 1
        end = self.text.find('"', start)
        if end >= 0:
            out = self.text[start:end]
            if out.isprintable() and "\\" not in out:
                self.pos = end + 1
                return out
        return self.string_slow(start)

    def string_slow(self, start):
        parts = []
        text = self.text
        pos = start
        while True:
            m = _STR_PART.match(text, pos)
            pos = m.end()
            parts.append(m.group())
            if pos == self.end:
                _truncated()
            c = text[pos]
            if c == '"':
                self.pos = pos + 1
                return "".join(parts)
            if c != "\\":
                self.pos = pos
                self.bad("invalid character")
            pos += 1
            if pos == self.end:
                _truncated()
            c = text[pos]
            pos += 1
            self.pos = pos
            if c == "u":
                parts.append(chr(self.escape("unexpected end of escaped utf-16 "
                                             "surrogate pair")))
                pos = self.pos
            else:
                c = _ESCAPES.get(c)
                if c is None:
                    self.bad("invalid escape character in string")
                parts.append(c)

    def codepoint(self):
        if self.end - self.pos < 4:
            _truncated()
        out = 0
        for c in self.text[self.pos:self.pos + 4]:
            self.pos += 1
            if c not in "0123456789abcdefABCDEF":
                self.bad("invalid character in unicode escape")
            out = out * 16 + int(c, 16)
        return out

    def escape(self, message):
        cp = self.codepoint()
        if 0xdc00 <= cp <= 0xdfff:
            self.bad("invalid utf-16 surrogate pair")
        if 0xd800 <= cp <= 0xdbff:
            if self.end - self.pos < 6:
                _truncated()
            if self.text[self.pos:self.pos + 2] != "\\u":
                self.bad(message)
            self.pos += 2
            low = self.codepoint()
            if not 0xdc00 <= low <= 0xdfff:
                self.bad("invalid utf-16 surrogate pair")
            cp = 0x10000 + ((cp - 0xd800) << 10 | low - 0xdc00)
        return cp

    # Values that nobody wants

    def skip(self):
        c = self.peek()
        if c == '"':
            self.skip_string()
        elif c == "{":
            self.pos += 1
            first = True
            while self.more_fields(first, "expected '\"'"):
                first = False
                self.skip_string()
                self.colon()
                self.skip()
        elif c == "[":
            self.pos += 1
            first = True
            while self.more_items(first):
                first = False
                self.skip()
        elif c == "n":
            self.skip_word("null")
        elif c == "t":
            self.skip_word("true")
        elif c == "f":
            self.skip_word("false")
        else:
            self.pos = self.match_number(False).end()

    def skip_word(self, word):
        pos = self.pos
        self.pos = pos + 1
        n = len(word)
        if self.end - pos < n:
            _truncated()
        if self.text[pos:pos + n] != word:
            self.bad("invalid character")
        self.pos = pos + n

    def skip_string(self):
        text = self.text
        pos = self.pos + 1
        while True:
            pos = _STR_PART.match(text, pos).end()
            self.pos = pos
            if pos == self.end:
                _truncated()
            c = text[pos]
            if c == '"':
                self.pos = pos + 1
                return
            if c != "\\":
                self.bad("invalid character")
            pos += 1
            self.pos = pos
            if pos == self.end:
                _truncated()
            c = text[pos]
            if c == "u":
                self.pos = pos + 1
                self.escape("unexpected end of hex escape")
                pos = self.pos
            elif c in _ESCAPES:
                pos += 1
            else:
                self.bad("invalid escaped character")

    def match_number(self, value=True):
        text = self.text
        m = _NUMBER.match(text, self.pos)
        if m is None:
            if text[self.pos] == "-":
                self.pos += 1
                if value and self.pos == self.end:
                    self.bad("invalid number")
            self.bad("invalid character")
        pos = m.end()
        if pos < self.end:
            c = text[pos]
            if c in "0123456789":
                self.pos = pos          # after a zero
                self.bad("invalid number")
            if c == "." and m.end(1) == pos:
                self.pos = pos + 1
                self.bad("invalid number")
            if c in "eE" and m[3] is None:
                pos += 1
                if text[pos:pos + 1] in ("+", "-"):
                    pos += 1
                self.pos = pos
                self.bad("invalid number")
        return m

    # Values

    def decode(self, node, path):
        types = node.types
        if types == 0:
            return self.raw()
        c = self.peek()
        if c == '"':
            out = self.decode_string(node, types, path)
        elif c == "{":
            out = self.decode_object(node, types, path)
        elif c == "[":
            out = self.decode_array(node, types, path)
        elif c == "n":
            self.word("null")
            if not types & (_ANY | _NONE):
                _wrong_type("null", node, path)
            out = None
        elif c == "t":
            self.word("true")
            out = _post_bool(True, node, path)
        elif c == "f":
            self.word("false")
            out = _post_bool(False, node, path)
        else:
            m = self.match_number()
            self.pos = m.end()
            out = _parse_number(m, node, path, self.strict, False, self.float_hook)
        if types & _CUSTOMS:
            return _decode_custom(out, self.hook, node, path)
        return out

    def decode_plain(self):
        try:
            out, self.pos = _scan_plain(self.text, self.pos)
        except (ValueError, StopIteration, _NotPlain):
            self.plain = False
            return None
        return out

    def raw(self):
        self.peek()
        start = self.pos
        self.skip()
        if self.data is None:
            self.data = self.text.encode("utf-8")
        return _raw_view(self.owner, self.data, self.offset(start), self.offset(self.pos))

    def decode_string(self, node, types, path):
        s = self.string()
        if types & (_ANY | _STR):
            if self.dirty:
                self.clean(s)
            return _check_str(s, node, path) if types & _C_STR else s
        if not self.strict:
            out = _parse_lax(s, node, path)
            if out is not _NOT_PARSED:
                return out
        if types & (_ENUM | _STRLITERAL | _DECIMAL):
            self.clean(s)
        return _parse_str(s, types, node, path)

    def decode_key(self, node, path):
        s = self.string()
        types = node.types
        if types & (_ANY | _STR):
            if self.dirty:
                self.clean(s)
            if types & _CUSTOMS:
                return _decode_custom(s, self.hook, node, path)
            return _check_str(s, node, path) if types & _C_STR else s
        if types & (_PARSED if self.strict else _PARSED_LAX):
            out = _maybe_number(s, node, path, self.strict)
            if out is not _NOT_PARSED:
                return out
        if types & (_ENUM | _STRLITERAL):
            self.clean(s)
        # Not a Decimal nor a bytearray: neither is a good key
        return _parse_str(s, types & ~(_DECIMAL | _BYTEARRAY), node, path)

    def decode_array(self, node, types, path):
        if types & _ANY and self.plain:
            out = self.decode_plain()
            if out is not None:
                return out
        self.pos += 1
        if types & _ANY:
            return self.decode_list(_ANY_NODE, path)
        if types & _LIST:
            out = self.decode_list(node.item, path)
            size = len(out)
        elif types & _VARTUPLE:
            out = tuple(self.decode_list(node.item, path))
            size = len(out)
        elif types & (_SET | _FROZENSET):
            out = self.decode_set(node.item, path)
            size = len(out)
            if types & _FROZENSET:
                out = frozenset(out)
        elif types & _FIXTUPLE:
            return self.decode_fixtuple(node.items, path)
        elif types & _NAMEDTUPLE:
            return self.decode_namedtuple(node.namedtuple, path)
        elif types & _STRUCT_ARRAY:
            return self.decode_struct_array(node.struct, path)
        elif types & _STRUCT_ARRAY_UNION:
            tag = self.first_tag(node.union.is_int, 1, path)
            info = _known_tag(tag, node.union, (path, 0))
            return self.struct_array_fields(info, path, 1)
        else:
            _wrong_type("array", node, path)
        if types & _C_ARRAY:
            _check_size(size, node.array_min, node.array_max, "array", path)
        return out

    def decode_list(self, item, path):
        out = []
        place = [path, 0]
        while self.more_items(not out):
            out.append(self.decode(item, place))
            place[1] += 1
        return out

    def decode_set(self, item, path):
        out = set()
        place = [path, 0]
        while self.more_items(place[1] == 0):
            val = self.decode(item, place)
            try:
                out.add(val)
            except TypeError:
                _unhashable(val, place)
            place[1] += 1
        return out

    def decode_fixtuple(self, items, path):
        out = []
        place = [path, 0]
        n = len(items)
        while self.more_items(not out):
            if place[1] >= n:
                break
            out.append(self.decode(items[place[1]], place))
            place[1] += 1
        else:
            if len(out) == n:
                return tuple(out)
        _fail(f"Expected `array` of length {n}", path)

    def decode_namedtuple(self, info, path):
        out = []
        place = [path, 0]
        n = len(info.keys)
        while self.more_items(not out):
            if place[1] >= n:
                _tuple_size(n + 1, info, path, False)
            out.append(self.decode(info.types[place[1]], place))
            place[1] += 1
        _tuple_size(len(out), info, path, False)
        return _make_tuple(info, out)

    def first_tag(self, is_int, size, path):
        if self.peek() == "]":
            _fail(f"Expected `array` of at least length {size}, got 0", path)
        return self.tag(is_int, (path, 0))

    def tag(self, is_int, path):
        c = self.peek()
        if not is_int:
            if c == '"':
                return self.clean(self.string())
            self.skip()
            _fail("Expected `str`", path)
        m = _NUMBER.match(self.text, self.pos)
        if m is not None and m.end() == m.end(1) and len(m.group()) < 22:
            x = int(m.group())
            c = self.text[m.end():m.end() + 1]
            if _I64_MIN <= x <= _U64_MAX and (not c or c not in "0123456789.eE"):
                self.pos = m.end()
                return x
        self.skip()
        _fail("Expected `int`", path)

    def decode_struct_array(self, info, path):
        if info.tag_value is None:
            return self.struct_array_fields(info, path, 0)
        st = info.st
        tag = self.first_tag(type(info.tag_value) is int, st.npos + 1, path)
        _same_tag(tag, info.tag_value, (path, 0))
        return self.struct_array_fields(info, path, 1)

    def struct_array_fields(self, info, path, start):
        types = info.types
        n = len(types)
        vals = []
        place = [path, start]
        first = start == 0
        while self.more_items(first):
            first = False
            i = len(vals)
            if i < n:
                vals.append(self.decode(types[i], place))
                place[1] += 1
            else:
                if info.forbid:
                    raise ValidationError(f"Expected `array` of at most length {n}")
                self.skip()
        i = len(vals)
        if i < n:
            if i < info.nrequired:
                _fail(f"Expected `array` of at least length {info.nrequired + start}, "
                      f"got {i + start}", path)
            vals.extend([_UNFILLED] * (n - i))
        return _finish_struct(info, vals, path)

    def decode_object(self, node, types, path):
        if types & _ANY and self.plain:
            out = self.decode_plain()
            if out is not None:
                return out
        self.pos += 1
        if types & _ANY:
            return self.decode_dict(_ANY_NODE, _ANY_NODE, path)
        if types & _DICT:
            out = self.decode_dict(node.key, node.val, path)
            if types & _C_MAP:
                _check_size(len(out), node.map_min, node.map_max, "object", path)
            return out
        if types & _STRUCT:
            return self.decode_struct(node.struct, path, True)
        if types & _STRUCT_UNION:
            return self.decode_struct_union(node.union, path)
        if types & _TYPEDDICT:
            info = node.typeddict
            _check_typeddict(info)
            out = {}
            self.fields(info, out, None, path)
            return _finish_typeddict(info, out, path)
        if types & _DATACLASS:
            info = node.dataclass
            out = _start_dataclass(info)
            self.fields(info, None, out, path)
            return _finish_dataclass(info, out, path)
        _wrong_type("object", node, path)

    def decode_dict(self, key_node, val_node, path):
        out = {}
        key_place = (path, _KEY)
        val_place = (path, ...)
        first = True
        while self.more_fields(first):
            first = False
            key = self.decode_key(key_node, key_place)
            self.colon()
            out[key] = self.decode(val_node, val_place)
        return out

    def fields(self, info, out, obj, path):
        """The fields of a TypedDict (`out`) or of a dataclass (`obj`)."""
        index = info.index
        first = True
        while self.more_fields(first):
            first = False
            key = self.string()
            self.colon()
            i = index.get(key, -1)
            if i < 0:
                self.skip()
                continue
            val = self.decode(info.types[i], (path, key))
            if out is None:
                _set(obj, info.keys[i], val)
            else:
                out[info.keys[i]] = val

    def decode_struct(self, info, path, first):
        index = info.index
        types = info.types
        vals = [_UNFILLED] * len(types)
        while self.more_fields(first):
            first = False
            key = self.string()
            self.colon()
            i = index.get(key, -1)
            if i >= 0:
                vals[i] = self.decode(types[i], (path, key))
            elif key == info.tag_field and info.tag_value is not None:
                place = (path, key)
                _same_tag(self.tag(type(info.tag_value) is int, place), info.tag_value,
                          place)
            elif info.forbid:
                _unknown_field(self.clean(key), path)
            else:
                self.skip()
        return _finish_struct(info, vals, path)

    def decode_struct_union(self, lookup, path):
        start = self.pos
        first = True
        field = lookup.tag_field
        while self.more_fields(first):
            key = self.string()
            self.colon()
            if key == field:
                place = (path, field)
                info = _known_tag(self.tag(lookup.is_int, place), lookup, place)
                if not first:
                    self.pos = start
                    first = True
                else:
                    first = False
                return self.decode_struct(info, path, first)
            first = False
            self.skip()
        _missing_field(field, path)

    # Another layout for the same message

    def layout(self, out, indent, depth):
        c = self.peek()
        if c != "[" and c != "{":
            start = self.pos
            self.skip()
            out.append(self.text[start:self.pos])
            return
        is_list = c == "["
        out.append(c)
        self.pos += 1
        inner = "" if indent <= 0 else "\n" + " " * (depth + indent)
        comma = ", " if indent == 0 else ","
        first = True
        while (self.more_items(first) if is_list
               else self.more_fields(first, "expected '\"'")):
            if not first:
                out.append(comma)
            first = False
            out.append(inner)
            if not is_list:
                self.layout(out, indent, depth + indent)
                self.colon()
                out.append(": " if indent >= 0 else ":")
            self.layout(out, indent, depth + indent)
        if not first and indent > 0:
            out.append("\n" + " " * depth)
        out.append("]" if is_list else "}")


def _json_reader(strict, hook, float_hook):
    out = _new(_JsonReader)
    out.strict = strict
    out.hook = hook
    out.float_hook = float_hook
    return out


class _Decoder:
    """What the two decoders have in common."""

    __slots__ = ("_type", "_node", "_strict", "_dec_hook", "_other_hook")

    def __init__(self, type=_Any, *, strict=True, dec_hook=None, **kwargs):
        name = self._hook_name
        hook = kwargs.pop(name, None)
        if kwargs:
            raise TypeError(f"Decoder() got an unexpected keyword argument "
                            f"'{next(iter(kwargs))}'")
        self._strict = bool(strict)
        self._dec_hook = _check_hook(dec_hook, "dec_hook")
        self._other_hook = _check_hook(hook, name)
        self._node = _type_node(type)
        self._type = type

    type = property(lambda self: self._type, doc="The Decoder type")
    strict = property(lambda self: self._strict, doc="The Decoder strict setting")
    dec_hook = property(lambda self: self._dec_hook, doc="The Decoder dec_hook")
    __class_getitem__ = classmethod(_BuiltinAlias)

    def __repr__(self):
        key = id(self)
        if key in _repr_running:
            return "..."
        _repr_running.add(key)
        try:
            return f"{self.__module__}.Decoder({self._type!r})"
        finally:
            _repr_running.discard(key)


class JSONDecoder(_Decoder):
    """A JSON decoder.

    Parameters
    ----------
    type : type, optional
        A Python type (in type annotation form) to decode the object as. If
        provided, the message will be type checked and decoded as the specified
        type. Defaults to `Any`, in which case the message will be decoded using
        the default JSON types.
    strict : bool, optional
        Whether type coercion rules should be strict. Setting to False enables a
        wider set of coercion rules from string to non-string types for all values.
        Default is True.
    dec_hook : callable, optional
        An optional callback for handling decoding custom types. Should have the
        signature ``dec_hook(type: Type, obj: Any) -> Any``, where ``type`` is the
        expected message type, and ``obj`` is the decoded representation composed
        of only basic JSON types. This hook should transform ``obj`` into type
        ``type``, or raise a ``NotImplementedError`` if unsupported.
    float_hook : callable, optional
        An optional callback for handling decoding untyped float literals. Should
        have the signature ``float_hook(val: str) -> Any``, where ``val`` is the raw
        string value of the JSON float. This hook is called to decode any "untyped"
        float value (e.g. ``typing.Any`` typed)."""

    __slots__ = ()
    _hook_name = "float_hook"
    float_hook = property(lambda self: self._other_hook, doc="The Decoder float_hook")

    def decode(self, buf, /):
        """Deserialize an object from JSON.

        Parameters
        ----------
        buf : bytes-like or str
            The message to decode.

        Returns
        -------
        obj : Any
            The deserialized object."""
        reader = _json_reader(self._strict, self._dec_hook, self._other_hook)
        reader.start(buf)
        out = reader.decode(self._node, None)
        reader.finish()
        return out

    def decode_lines(self, buf, /):
        """Decode a list of items from newline-delimited JSON.

        Parameters
        ----------
        buf : bytes-like or str
            The message to decode.

        Returns
        -------
        items : list
            A list of decoded objects."""
        reader = _json_reader(self._strict, self._dec_hook, self._other_hook)
        reader.start(buf)
        out = []
        place = [None, 0]
        text = reader.text
        while True:
            while reader.pos < reader.end and text[reader.pos] in " \n\r\t":
                reader.pos += 1
            if reader.pos == reader.end:
                return out
            out.append(reader.decode(self._node, place))
            place[1] += 1


JSONDecoder.__name__ = JSONDecoder.__qualname__ = "Decoder"
JSONDecoder.__module__ = "msgspec.json"


def json_decode(buf, /, *, type=_Any, strict=True, dec_hook=None, **kwargs):
    """Deserialize an object from JSON.

    Parameters
    ----------
    buf : bytes-like or str
        The message to decode.
    type : type, optional
        A Python type (in type annotation form) to decode the object as. If
        provided, the message will be type checked and decoded as the specified
        type. Defaults to `Any`, in which case the message will be decoded using
        the default JSON types.
    strict : bool, optional
        Whether type coercion rules should be strict. Setting to False enables a
        wider set of coercion rules from string to non-string types for all values.
        Default is True.
    dec_hook : callable, optional
        An optional callback for handling decoding custom types.

    Returns
    -------
    obj : Any
        The deserialized object."""
    if kwargs:
        raise TypeError("Extra keyword arguments provided")
    reader = _json_reader(bool(strict), _check_hook(dec_hook, "dec_hook"), None)
    node = _ANY_NODE if type is _Any else _type_node(type)
    reader.start(buf)
    out = reader.decode(node, None)
    reader.finish()
    return out


def json_format(buf, *, indent=2):
    """Format an existing JSON message, usually to be more human readable.

    Parameters
    ----------
    buf : bytes-like or str
        The JSON message to format.
    indent : int, optional
        How many spaces to indent for a single indentation level. Defaults to 2.
        Set to 0 to format the message as a single line, with spaces added between
        items for readability. Set to -1 to strip all unnecessary whitespace to
        minimize the message size.

    Returns
    -------
    output : bytes or str
        The formatted JSON message. Returns a str if input is a str, bytes
        otherwise."""
    if type(indent) is not int:
        raise TypeError(f"'{_tp_name(type(indent))}' object cannot be interpreted as an "
                        "integer")
    reader = _json_reader(True, None, None)
    reader.start(buf)
    out = []
    reader.layout(out, -1 if indent < 0 else indent, 0)
    reader.finish()
    out = "".join(out)
    if type(buf) is str:
        return out
    return out.encode("utf-8", "surrogateescape")


# ---- MessagePack decoder

_OP_NAMES = {0xc0: "null", 0xc2: "bool", 0xc3: "bool", 0xca: "float", 0xcb: "float",
             0xd9: "str", 0xda: "str", 0xdb: "str", 0xc4: "bytes", 0xc5: "bytes",
             0xc6: "bytes", 0xdc: "array", 0xdd: "array", 0xde: "object",
             0xdf: "object"}
for _i in (0xcc, 0xcd, 0xce, 0xcf, 0xd0, 0xd1, 0xd2, 0xd3):
    _OP_NAMES[_i] = "int"
for _i in (0xd4, 0xd5, 0xd6, 0xd7, 0xd8, 0xc7, 0xc8, 0xc9):
    _OP_NAMES[_i] = "ext"
_unpack = _struct.unpack


def _op_name(op):
    if op < 0x80 or op >= 0xe0:
        return "int"
    if op >= 0xa0:
        return "str" if op < 0xc0 else _OP_NAMES.get(op, "unknown")
    return "array" if op >= 0x90 else "object"


class _MsgpackReader:
    """The state of the reading of one MessagePack message."""

    __slots__ = ("owner", "data", "pos", "strict", "hook", "ext_hook")

    def start(self, data):
        self.owner = data
        self.data = _message(data)
        self.pos = 0

    def finish(self):
        if self.pos != len(self.data):
            raise DecodeError("MessagePack data is malformed: trailing characters "
                              f"(byte {self.pos})")

    def op(self):
        pos = self.pos
        if pos >= len(self.data):
            _truncated()
        self.pos = pos + 1
        return self.data[pos]

    def take(self, n):
        pos = self.pos
        end = pos + n
        if end > len(self.data):
            _truncated()
        self.pos = end
        return self.data[pos:end]

    def size(self, n):
        return int.from_bytes(self.take(n), "big")

    def bad_op(self, op):
        raise DecodeError("MessagePack data is malformed: invalid opcode "
                          f"'\\x{op:02x}' (byte {self.pos - 1})")

    def skip(self):
        op = self.op()
        if op < 0x80 or op >= 0xe0:
            return
        if op >= 0xc0:
            if op <= 0xc3 and op != 0xc1:
                return
            if 0xca <= op <= 0xd3:
                self.take((4, 8, 1, 2, 4, 8, 1, 2, 4, 8)[op - 0xca])
            elif 0xd9 <= op <= 0xdb:
                self.take(self.size(1 << (op - 0xd9)))
            elif 0xc4 <= op <= 0xc6:
                self.take(self.size(1 << (op - 0xc4)))
            elif op == 0xdc or op == 0xdd:
                self.skip_items(self.size(2 if op == 0xdc else 4))
            elif op == 0xde or op == 0xdf:
                self.skip_items(2 * self.size(2 if op == 0xde else 4))
            elif 0xd4 <= op <= 0xd8:
                self.take((1 << (op - 0xd4)) + 1)
            elif 0xc7 <= op <= 0xc9:
                self.take(self.size(1 << (op - 0xc7)) + 1)
            else:
                self.bad_op(op)
        elif op >= 0xa0:
            self.take(op & 0x1f)
        elif op >= 0x90:
            self.skip_items(op & 0x0f)
        else:
            self.skip_items(2 * (op & 0x0f))

    def skip_items(self, n):
        for _ in range(n):
            self.skip()

    def text(self, path):
        """A field name or a tag."""
        op = self.op()
        if 0xa0 <= op < 0xc0:
            data = self.take(op & 0x1f)
        elif 0xd9 <= op <= 0xdb:
            data = self.take(self.size(1 << (op - 0xd9)))
        else:
            _fail(f"Expected `str`, got `{_op_name(op)}`", path)
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("utf-8", "surrogateescape")

    def tag(self, is_int, path):
        if not is_int:
            return self.clean(self.text(path))
        op = self.op()
        if _op_name(op) != "int":
            _fail(f"Expected `int`, got `{_op_name(op)}`", path)
        return self.integer(op)

    def clean(self, s):
        try:
            s.encode("utf-8")
        except UnicodeEncodeError:
            raise DecodeError("Invalid UTF-8 encoded string") from None
        return s

    def integer(self, op):
        if op < 0x80:
            return op
        if op >= 0xe0:
            return op - 0x100
        if op <= 0xcf:
            return int.from_bytes(self.take(1 << (op - 0xcc)), "big")
        return int.from_bytes(self.take(1 << (op - 0xd0)), "big", signed=True)

    def decode(self, node, path, is_key):
        types = node.types
        if types == 0:
            start = self.pos
            self.skip()
            return _raw_view(self.owner, self.data, start, self.pos)
        op = self.op()
        if op < 0x80:
            out = _post_int(op, node, path, self.strict, "int")
        elif op >= 0xe0:
            out = _post_int(op - 0x100, node, path, self.strict, "int")
        elif op < 0x90:
            out = self.decode_map(op & 0x0f, node, types, path, is_key)
        elif op < 0xa0:
            out = self.decode_array(op & 0x0f, node, types, path, is_key)
        elif op < 0xc0:
            out = self.decode_str(op & 0x1f, node, types, path)
        elif op == 0xc0:
            if not types & (_ANY | _NONE):
                _wrong_type("None", node, path)
            out = None
        elif op == 0xc2:
            out = _post_bool(False, node, path)
        elif op == 0xc3:
            out = _post_bool(True, node, path)
        elif 0xcc <= op <= 0xd3:
            out = _post_int(self.integer(op), node, path, self.strict, "int")
        elif op == 0xcb:
            out = self.decode_float(_unpack(">d", self.take(8))[0], node, types, path)
        elif op == 0xca:
            out = self.decode_float(_unpack(">f", self.take(4))[0], node, types, path)
        elif 0xd9 <= op <= 0xdb:
            out = self.decode_str(self.size(1 << (op - 0xd9)), node, types, path)
        elif 0xc4 <= op <= 0xc6:
            out = self.decode_bin(self.size(1 << (op - 0xc4)), node, types, path)
        elif op == 0xdc or op == 0xdd:
            out = self.decode_array(self.size(2 if op == 0xdc else 4), node, types, path,
                                    is_key)
        elif op == 0xde or op == 0xdf:
            out = self.decode_map(self.size(2 if op == 0xde else 4), node, types, path,
                                  is_key)
        elif 0xd4 <= op <= 0xd8:
            out = self.decode_ext(1 << (op - 0xd4), node, types, path)
        elif 0xc7 <= op <= 0xc9:
            out = self.decode_ext(self.size(1 << (op - 0xc7)), node, types, path)
        else:
            self.bad_op(op)
        if types & _CUSTOMS:
            return _decode_custom(out, self.hook, node, path)
        return out

    def decode_float(self, x, node, types, path):
        if types & _DECIMAL and not types & (_ANY | _FLOAT):
            return _decimal_from_float(x)
        return _post_float(x, node, path, self.strict, "float")

    def decode_str(self, size, node, types, path):
        data = self.take(size)
        try:
            s = data.decode("utf-8")
        except UnicodeDecodeError:
            if types & (_ANY | _STR | _ENUM | _STRLITERAL | _DECIMAL):
                raise DecodeError("Invalid UTF-8 encoded string") from None
            s = data.decode("utf-8", "surrogateescape")
        if types & (_ANY | _STR):
            return _check_str(s, node, path) if types & _C_STR else s
        if not self.strict:
            out = _parse_lax(s, node, path)
            if out is not _NOT_PARSED:
                return out
        return _parse_str(s, types & ~_ANY_BYTES, node, path)

    def view(self, start, end):
        view = memoryview(self.owner)
        if view.ndim != 1 or view.itemsize != 1 or view.format != "B":
            view = view.cast("B")
        return view[start:end]

    def decode_bin(self, size, node, types, path):
        if types & _C_BYTES:
            _check_size(size, node.bytes_min, node.bytes_max, "bytes", path)
        data = self.take(size)
        if types & (_ANY | _BYTES):
            return data
        if types & _BYTEARRAY:
            return bytearray(data)
        if types & _UUID_T:
            return _uuid_from_bytes(data, path)
        if types & _MEMORYVIEW:
            return self.view(self.pos - size, self.pos)
        _wrong_type("bytes", node, path)

    def decode_ext(self, size, node, types, path):
        code = self.op()
        if code > 127:
            code -= 256
        data = self.take(size)
        if types & _DATETIME and code == -1:
            return self.timestamp(data, node, path)
        if types & _EXT:
            return _ext_new(code, data)
        if not types & _ANY:
            _wrong_type("ext", node, path)
        if code == -1:
            return self.timestamp(data, node, path)
        if self.ext_hook is None:
            return _ext_new(code, data)
        return self.ext_hook(code, self.view(self.pos - size, self.pos))

    def timestamp(self, data, node, path):
        size = len(data)
        if size == 4:
            secs = int.from_bytes(data, "big")
            nanos = 0
        elif size == 8:
            x = int.from_bytes(data, "big")
            secs = x & 0x3ffffffff
            nanos = x >> 34
        elif size == 12:
            nanos, secs = _unpack(">Iq", data)
        else:
            _fail("Invalid MessagePack timestamp", path)
        if nanos > 999999999:
            _fail("Invalid MessagePack timestamp: nanoseconds out of range", path)
        return _from_epoch(secs, nanos, node, path)

    def decode_array(self, size, node, types, path, is_key):
        if types & _C_ARRAY:
            _check_size(size, node.array_min, node.array_max, "array", path)
        if types & _ANY:
            out = self.decode_items(size, _ANY_NODE, path, is_key)
            return tuple(out) if is_key else out
        if types & _LIST:
            return self.decode_items(size, node.item, path, False)
        if types & _VARTUPLE:
            return tuple(self.decode_items(size, node.item, path,
                                           is_key and size <= 16))
        if types & (_SET | _FROZENSET):
            out = set()
            place = [path, 0]
            for i in range(size):
                place[1] = i
                val = self.decode(node.item, place, True)
                try:
                    out.add(val)
                except TypeError:
                    _unhashable(val, place)
            return frozenset(out) if types & _FROZENSET else out
        if types & _FIXTUPLE:
            if size != len(node.items):
                _fail(f"Expected `array` of length {len(node.items)}, got {size}", path)
            return tuple(self.decode_each(size, node.items, path, is_key))
        if types & _NAMEDTUPLE:
            info = node.namedtuple
            _tuple_size(size, info, path)
            return _make_tuple(info, self.decode_each(size, info.types, path, is_key))
        if types & _STRUCT_ARRAY:
            return self.decode_struct_array(size, node.struct, path, is_key, False)
        if types & _STRUCT_ARRAY_UNION:
            if size == 0:
                _fail("Expected `array` of at least length 1, got 0", path)
            place = (path, 0)
            info = _known_tag(self.tag(node.union.is_int, place), node.union, place)
            return self.decode_struct_array(size, info, path, is_key, True)
        _wrong_type("array", node, path)

    def decode_items(self, size, item, path, is_key):
        out = []
        place = [path, 0]
        for i in range(size):
            place[1] = i
            out.append(self.decode(item, place, is_key))
        return out

    def decode_each(self, size, items, path, is_key):
        out = []
        place = [path, 0]
        for i in range(size):
            place[1] = i
            out.append(self.decode(items[i], place, is_key))
        return out

    def decode_struct_array(self, size, info, path, is_key, has_tag):
        tagged = info.tag_value is not None
        if size < info.nrequired + tagged:
            _fail(f"Expected `array` of at least length {info.nrequired + tagged}, "
                  f"got {size}", path)
        place = [path, 0]
        if tagged:
            if not has_tag:
                _same_tag(self.tag(type(info.tag_value) is int, place), info.tag_value,
                          place)
            size -= 1
            place[1] = 1
        types = info.types
        n = len(types)
        vals = []
        for i in range(min(size, n)):
            vals.append(self.decode(types[i], place, is_key))
            place[1] += 1
        if size < n:
            vals.extend([_UNFILLED] * (n - size))
        elif size > n:
            if info.forbid:
                _fail(f"Expected `array` of at most length {n}, got {size}", path)
            self.skip_items(size - n)
        return _finish_struct(info, vals, path)

    def decode_map(self, size, node, types, path, is_key):
        if types & _STRUCT:
            return self.decode_struct(size, node.struct, path, is_key)
        if types & _TYPEDDICT:
            info = node.typeddict
            _check_typeddict(info)
            out = {}
            self.fields(size, info, out, None, path)
            return _finish_typeddict(info, out, path)
        if types & _DATACLASS:
            info = node.dataclass
            out = _start_dataclass(info)
            self.fields(size, info, None, out, path)
            return _finish_dataclass(info, out, path)
        if types & (_DICT | _ANY):
            if types & _C_MAP:
                _check_size(size, node.map_min, node.map_max, "object", path)
            if types & _ANY:
                return self.decode_dict(size, _ANY_NODE, _ANY_NODE, path)
            return self.decode_dict(size, node.key, node.val, path)
        if types & _STRUCT_UNION:
            return self.decode_struct_union(size, node.union, path, is_key)
        _wrong_type("object", node, path)

    def decode_dict(self, size, key_node, val_node, path):
        out = {}
        key_place = (path, _KEY)
        val_place = (path, ...)
        for _ in range(size):
            key = self.decode(key_node, key_place, True)
            val = self.decode(val_node, val_place, False)
            try:
                out[key] = val
            except TypeError:
                raise DecodeError("MessagePack data is malformed: map keys must be "
                                  f"hashable (byte {self.pos})") from None
        return out

    def fields(self, size, info, out, obj, path):
        """The fields of a TypedDict (`out`) or of a dataclass (`obj`)."""
        index = info.index
        key_place = (path, _KEY)
        for _ in range(size):
            key = self.text(key_place)
            i = index.get(key, -1)
            if i < 0:
                self.skip()
                continue
            val = self.decode(info.types[i], (path, key), False)
            if out is None:
                _set(obj, info.keys[i], val)
            else:
                out[info.keys[i]] = val

    def decode_struct(self, size, info, path, is_key):
        index = info.index
        types = info.types
        vals = [_UNFILLED] * len(types)
        key_place = (path, _KEY)
        for _ in range(size):
            key = self.text(key_place)
            i = index.get(key, -1)
            if i >= 0:
                vals[i] = self.decode(types[i], (path, key), is_key)
            elif key == info.tag_field and info.tag_value is not None:
                place = (path, key)
                _same_tag(self.tag(type(info.tag_value) is int, place), info.tag_value,
                          place)
            elif info.forbid:
                _unknown_field(self.clean(key), path)
            else:
                self.skip()
        return _finish_struct(info, vals, path)

    def decode_struct_union(self, size, lookup, path, is_key):
        start = self.pos
        field = lookup.tag_field
        key_place = (path, _KEY)
        for i in range(size):
            if self.text(key_place) == field:
                place = (path, field)
                info = _known_tag(self.tag(lookup.is_int, place), lookup, place)
                if i == 0:
                    size -= 1
                else:
                    self.pos = start
                return self.decode_struct(size, info, path, is_key)
            self.skip()
        _missing_field(field, path)


def _msgpack_reader(strict, hook, ext_hook):
    out = _new(_MsgpackReader)
    out.strict = strict
    out.hook = hook
    out.ext_hook = ext_hook
    return out


class MsgpackDecoder(_Decoder):
    """A MessagePack decoder.

    Parameters
    ----------
    type : type, optional
        A Python type (in type annotation form) to decode the object as. If
        provided, the message will be type checked and decoded as the specified
        type. Defaults to `Any`, in which case the message will be decoded using
        the default MessagePack types.
    strict : bool, optional
        Whether type coercion rules should be strict. Setting to False enables a
        wider set of coercion rules from string to non-string types for all values.
        Default is True.
    dec_hook : callable, optional
        An optional callback for handling decoding custom types. Should have the
        signature ``dec_hook(type: Type, obj: Any) -> Any``, where ``type`` is the
        expected message type, and ``obj`` is the decoded representation composed
        of only basic MessagePack types. This hook should transform ``obj`` into
        type ``type``, or raise a ``NotImplementedError`` if unsupported.
    ext_hook : callable, optional
        An optional callback for decoding MessagePack extensions. Should have the
        signature ``ext_hook(code: int, data: memoryview) -> Any``. If provided,
        this will be called to deserialize all extension types found in the
        message. Note that ``data`` is a memoryview into the larger message
        buffer - any references created to the underlying buffer without copying
        the data out will cause the full message buffer to persist in memory."""

    __slots__ = ()
    _hook_name = "ext_hook"
    ext_hook = property(lambda self: self._other_hook, doc="The Decoder ext_hook")

    def decode(self, buf, /):
        """Deserialize an object from MessagePack.

        Parameters
        ----------
        buf : bytes-like
            The message to decode.

        Returns
        -------
        obj : Any
            The deserialized object."""
        reader = _msgpack_reader(self._strict, self._dec_hook, self._other_hook)
        reader.start(buf)
        out = reader.decode(self._node, None, False)
        reader.finish()
        return out


MsgpackDecoder.__name__ = MsgpackDecoder.__qualname__ = "Decoder"
MsgpackDecoder.__module__ = "msgspec.msgpack"


def msgpack_decode(buf, /, *, type=_Any, strict=True, dec_hook=None, ext_hook=None,
                   **kwargs):
    """Deserialize an object from MessagePack.

    Parameters
    ----------
    buf : bytes-like
        The message to decode.
    type : type, optional
        A Python type (in type annotation form) to decode the object as. If
        provided, the message will be type checked and decoded as the specified
        type. Defaults to `Any`, in which case the message will be decoded using
        the default MessagePack types.
    strict : bool, optional
        Whether type coercion rules should be strict. Setting to False enables a
        wider set of coercion rules from string to non-string types for all values.
        Default is True.
    dec_hook : callable, optional
        An optional callback for handling decoding custom types.
    ext_hook : callable, optional
        An optional callback for decoding MessagePack extensions.

    Returns
    -------
    obj : Any
        The deserialized object."""
    if kwargs:
        raise TypeError("Extra keyword arguments provided")
    reader = _msgpack_reader(bool(strict), _check_hook(dec_hook, "dec_hook"),
                             _check_hook(ext_hook, "ext_hook"))
    node = _ANY_NODE if type is _Any else _type_node(type)
    reader.start(buf)
    out = reader.decode(node, None, False)
    reader.finish()
    return out


# ---- convert

_BUILTIN_FLAGS = {bytes: _BYTES, bytearray: _BYTEARRAY, memoryview: _MEMORYVIEW,
                  _datetime: _DATETIME, _date: _DATE, _time: _TIME,
                  _timedelta: _TIMEDELTA, _UUID: _UUID_T, _Decimal: _DECIMAL}


class _GetAttr:
    """How `convert` takes the fields out of an object."""

    __slots__ = ("obj", "items")

    def __init__(self, obj, items):
        self.obj = obj
        self.items = items

    def get(self, name):
        try:
            return getattr(self.obj, name)
        except (AttributeError, KeyError):
            pass
        if self.items:
            try:
                return self.obj[name]
            except (AttributeError, KeyError):
                pass
        return _UNFILLED


class _Converter:
    __slots__ = ("hook", "builtin", "str_keys", "from_attributes", "strict")

    def convert(self, obj, node, path):
        types = node.types
        if types & (_CUSTOMS | _ANY):
            if types & _CUSTOMS:
                return _decode_custom(obj, self.hook, node, path)
            return obj
        t = type(obj)
        if t is str or isinstance(obj, str):
            return self.convert_str(obj, False, node, path)
        if t is bool:
            return _post_bool(obj, node, path)
        if t is int or isinstance(obj, int):
            return self.convert_int(obj, t, node, types, path)
        if t is float:
            if types & _DECIMAL and not types & (_FLOAT | self.builtin):
                return _decimal_from_float(obj)
            return _post_float(obj, node, path, self.strict, "float")
        if t is tuple or isinstance(obj, list):
            return self.convert_seq(obj, node, types, path)
        if isinstance(obj, dict):
            return self.convert_dict(obj, node, types, path)
        if obj is None:
            if types & _NONE:
                return None
            _wrong_type("null", node, path)
        if isinstance(obj, bytes) or t is bytearray or t is memoryview:
            return self.convert_bytes(obj, t, node, types, path)
        if t is _datetime:
            if types & _DATETIME:
                _check_tz(obj.tzinfo, node, path)
                return obj
            _wrong_type("datetime", node, path)
        if t is _time:
            if types & _TIME:
                _check_tz(obj.tzinfo, node, path)
                return obj
            _wrong_type("time", node, path)
        if t is _date:
            if types & _DATE:
                return obj
            _wrong_type("date", node, path)
        if t is _timedelta:
            if types & _TIMEDELTA:
                return obj
            _wrong_type("duration", node, path)
        if isinstance(obj, _UUID):
            if types & _UUID_T:
                return obj
            _wrong_type("uuid", node, path)
        if t is _Decimal:
            if types & _DECIMAL:
                return obj
            if types & _FLOAT:
                return _post_float(float(obj), node, path, self.strict, "float")
            _wrong_type("decimal", node, path)
        if isinstance(t, _EnumMeta):
            if types & _ENUM and node.strs.cls is t:
                return obj
            _wrong_type(_tp_name(t), node, path)
        if t is Ext:
            if types & _EXT:
                return obj
            _wrong_type("ext", node, path)
        if t is Raw:
            if types == 0:
                return obj
            _wrong_type("raw", node, path)
        if isinstance(obj, (set, frozenset)):
            if types & (_LIST | _SET | _FROZENSET | _VARTUPLE):
                return self.convert_seq(tuple(obj), node, types, path)
            if types & _C_ARRAY:
                _check_size(len(obj), node.array_min, node.array_max, "array", path)
            _wrong_type("set", node, path)
        return self.convert_other(obj, t, node, types, path)

    def convert_int(self, obj, t, node, types, path):
        if t is not int:
            obj = int.__int__(obj)
        if types & (_INT | _INTENUM | _INTLITERAL):
            return _post_int(obj, node, path, True, "int")
        if types & _FLOAT:
            try:
                x = float(obj)
            except OverflowError:
                x = None
            if x is None:
                _fail("Number out of range", path)
            return _check_float(x, node, path) if types & _C_FLOAT else x
        if types & _DECIMAL and not self.builtin & _DECIMAL:
            return _Decimal(obj)
        if not self.strict:
            if types & _BOOL and (obj == 0 or obj == 1):
                return obj == 1
            if types & _DATETIME:
                return _from_epoch(obj, 0, node, path)
            if types & _TIMEDELTA:
                return _timedelta_from_int(obj, path)
        _wrong_type("int", node, path)

    def convert_str(self, obj, is_key, node, path):
        types = node.types
        if types & (_ANY | _STR):
            if types & _CUSTOMS:
                return _decode_custom(obj, self.hook, node, path)
            return _check_str(obj, node, path) if types & _C_STR else obj
        s = obj if type(obj) is str else _str_of(obj)
        if not s.isascii():
            s.encode("utf-8")
        if not self.strict:
            out = _parse_lax(s, node, path)
            if out is not _NOT_PARSED:
                return out
        if is_key and self.str_keys:
            if types & (_PARSED if self.strict else _PARSED_LAX):
                out = _maybe_number(s, node, path, self.strict)
                if out is not _NOT_PARSED:
                    return out
        else:
            types &= ~self.builtin
        return _parse_str(s, types, node, path)

    def convert_bytes(self, obj, t, node, types, path):
        if types & _ANY_BYTES:
            if types & _C_BYTES:
                _check_size(obj.nbytes if t is memoryview else len(obj), node.bytes_min,
                            node.bytes_max, "bytes", path)
            if types & _BYTES:
                return obj if t is bytes else bytes(obj)
            if types & _BYTEARRAY:
                return obj if t is bytearray else bytearray(obj)
            return obj if t is memoryview else memoryview(obj)
        if types & _UUID_T and not self.builtin & _UUID_T:
            return _uuid_from_bytes(_contiguous(obj) if t is memoryview else obj, path)
        _wrong_type("bytes", node, path)

    def convert_seq(self, obj, node, types, path):
        size = len(obj)
        if types & _C_ARRAY:
            _check_size(size, node.array_min, node.array_max, "array", path)
        place = [path, 0]
        if types & (_LIST | _VARTUPLE):
            item = node.item
            out = []
            for val in obj:
                out.append(self.convert(val, item, place))
                place[1] += 1
            return tuple(out) if types & _VARTUPLE else out
        if types & (_SET | _FROZENSET):
            item = node.item
            out = set()
            for val in obj:
                val = self.convert(val, item, place)
                try:
                    out.add(val)
                except TypeError:
                    _unhashable(val, place)
                place[1] += 1
            return frozenset(out) if types & _FROZENSET else out
        if types & _FIXTUPLE:
            if size != len(node.items):
                _fail(f"Expected `array` of length {len(node.items)}, got {size}", path)
            return tuple(self.convert_each(obj, node.items, place))
        if types & _NAMEDTUPLE:
            info = node.namedtuple
            _tuple_size(size, info, path)
            return _make_tuple(info, self.convert_each(obj, info.types, place))
        if types & _STRUCT_ARRAY:
            return self.convert_struct_array(obj, size, node.struct, path, False)
        if types & _STRUCT_ARRAY_UNION:
            if size == 0:
                _fail("Expected `array` of at least length 1, got 0", path)
            info = self.lookup_tag(obj[0], node.union, place)
            return self.convert_struct_array(obj, size, info, path, True)
        _wrong_type("array", node, path)

    def convert_each(self, obj, types, place):
        out = []
        for val in obj:
            out.append(self.convert(val, types[place[1]], place))
            place[1] += 1
        return out

    def check_tag_type(self, tag, is_int, path):
        if type(tag) is not (int if is_int else str):
            _fail(f"Expected `{'int' if is_int else 'str'}`, got "
                  f"`{_tp_name(type(tag))}`", path)

    def lookup_tag(self, tag, lookup, path):
        self.check_tag_type(tag, lookup.is_int, path)
        info = lookup.table.get(tag)
        if info is None:
            _fail(f"Invalid value {tag!r}", path)
        return info

    def match_tag(self, tag, info, path):
        self.check_tag_type(tag, type(info.tag_value) is int, path)
        if tag != info.tag_value:
            _fail(f"Invalid value {tag!r}", path)

    def convert_struct_array(self, obj, size, info, path, has_tag):
        tagged = info.tag_value is not None
        if size < info.nrequired + tagged:
            _fail(f"Expected `array` of at least length {info.nrequired + tagged}, "
                  f"got {size}", path)
        place = [path, 0]
        if tagged:
            if not has_tag:
                self.match_tag(obj[0], info, place)
            size -= 1
            place[1] = 1
        types = info.types
        n = len(types)
        vals = []
        for i in range(min(size, n)):
            vals.append(self.convert(obj[place[1]], types[i], place))
            place[1] += 1
        if size < n:
            vals.extend([_UNFILLED] * (n - size))
        elif size > n and info.forbid:
            _fail(f"Expected `array` of at most length {n}, got {size}", path)
        return _finish_struct(info, vals, path)

    def convert_dict(self, obj, node, types, path):
        if types & _DICT:
            return self.dict_to_dict(obj, node, types, path)
        if types & _STRUCT:
            return self.dict_to_struct(obj, node.struct, path, False)
        if types & _STRUCT_UNION:
            field = node.union.tag_field
            tag = dict.get(obj, field, _UNFILLED)
            if tag is _UNFILLED:
                _missing_field(field, path)
            info = self.lookup_tag(tag, node.union, (path, field))
            return self.dict_to_struct(obj, info, path, True)
        if types & _TYPEDDICT:
            info = node.typeddict
            _check_typeddict(info)
            out = {}
            self.dict_fields(obj, info, out, None, path)
            return _finish_typeddict(info, out, path)
        if types & _DATACLASS:
            info = node.dataclass
            out = _start_dataclass(info)
            self.dict_fields(obj, info, None, out, path)
            return _finish_dataclass(info, out, path)
        _wrong_type("object", node, path)

    def dict_to_dict(self, obj, node, types, path):
        if types & _C_MAP:
            _check_size(dict.__len__(obj), node.map_min, node.map_max, "object", path)
        out = {}
        key_place = (path, _KEY)
        val_place = (path, ...)
        for key, val in dict.items(obj):
            if type(key) is str:
                key = self.convert_str(key, True, node.key, key_place)
            else:
                key = self.convert(key, node.key, key_place)
            val = self.convert(val, node.val, val_place)
            try:
                out[key] = val
            except TypeError:
                _unhashable(key, key_place)
        return out

    def dict_fields(self, obj, info, out, target, path):
        index = info.index
        for key, val in dict.items(obj):
            if type(key) is not str:
                _fail("Expected `str`", (path, _KEY))
            i = index.get(key, -1)
            if i >= 0:
                val = self.convert(val, info.types[i], (path, key))
                if out is None:
                    _set(target, info.keys[i], val)
                else:
                    out[info.keys[i]] = val

    def dict_to_struct(self, obj, info, path, has_tag):
        index = info.index
        types = info.types
        vals = [_UNFILLED] * len(types)
        for key, val in dict.items(obj):
            if type(key) is not str:
                _fail("Expected `str`", (path, _KEY))
            i = index.get(key, -1)
            if i >= 0:
                vals[i] = self.convert(val, types[i], (path, key))
            elif key == info.tag_field and info.tag_value is not None:
                if not has_tag:
                    self.match_tag(val, info, (path, key))
            elif info.forbid:
                _unknown_field(key, path)
        return _finish_struct(info, vals, path)

    def convert_other(self, obj, t, node, types, path):
        if types & (_STRUCT | _STRUCT_ARRAY):
            if node.struct.cls is t:
                return obj
        elif types & (_STRUCT_UNION | _STRUCT_ARRAY_UNION):
            for info in node.union.table.values():
                if info.cls is t:
                    return obj
        elif types & _DATACLASS:
            if node.dataclass.cls is t:
                return obj
        elif types & _NAMEDTUPLE:
            if node.namedtuple.cls is t:
                return obj
        if isinstance(obj, tuple):
            return self.convert_seq(tuple(tuple.__iter__(obj)), node, types, path)
        is_mapping = _type_attr(t, "__getitem__") is not None
        if is_mapping and types & _DICT:
            if not hasattr(obj, "keys"):
                _wrong_type(_tp_name(t), node, path)
            temp = {}
            for key in obj.keys():
                temp[key] = obj[key]
            return self.dict_to_dict(temp, node, types, path)
        if is_mapping or self.from_attributes:
            getter = _GetAttr(obj, is_mapping)
            arrays = self.from_attributes
            if types & _STRUCT or (arrays and types & _STRUCT_ARRAY):
                return self.object_to_struct(getter, node.struct, path, False)
            if types & _STRUCT_UNION or (arrays and types & _STRUCT_ARRAY_UNION):
                field = node.union.tag_field
                tag = getter.get(field)
                if tag is _UNFILLED:
                    _missing_field(field, path)
                info = self.lookup_tag(tag, node.union, (path, field))
                return self.object_to_struct(getter, info, path, True)
            if types & _DATACLASS:
                return self.object_to_dataclass(getter, node.dataclass, path)
            if is_mapping and types & _TYPEDDICT:
                return self.mapping_to_typeddict(obj, node.typeddict, path)
        _wrong_type(_tp_name(t), node, path)

    def object_to_struct(self, getter, info, path, has_tag):
        st = info.st
        if info.tag_value is not None and not has_tag:
            tag = getter.get(info.tag_field)
            if tag is not _UNFILLED:
                self.match_tag(tag, info, (path, info.tag_field))
        # With renamed fields the first one found tells which names to use
        names = st.fields if st.fields is st.encode_fields else None
        vals = []
        i = 0
        for name in st.fields:
            if names is not None:
                name = names[i]
                val = getter.get(name)
            else:
                val = getter.get(name)
                other = st.encode_fields[i]
                if name != other:
                    if val is not _UNFILLED:
                        names = st.fields
                    else:
                        val = getter.get(other)
                        if val is not _UNFILLED:
                            name = other
                            names = st.encode_fields
            if val is not _UNFILLED:
                val = self.convert(val, info.types[i], (path, name))
            elif i < st.npos or st.defaults[i - st.npos] is NODEFAULT:
                _missing_field(name, path)
            vals.append(val)
            i += 1
        return _finish_struct(info, vals, path)

    def object_to_dataclass(self, getter, info, path):
        out = _start_dataclass(info)
        i = 0
        for name in info.keys:
            val = getter.get(name)
            if val is _UNFILLED:
                val = _dataclass_default(info, i, path)
            else:
                val = self.convert(val, info.types[i], (path, name))
            _set(out, name, val)
            i += 1
        if info.post_init is not None:
            _call_wrapped(info.post_init, out, path)
        return out

    def mapping_to_typeddict(self, obj, info, path):
        _check_typeddict(info)
        out = {}
        i = 0
        for name in info.keys:
            try:
                val = obj[name]
            except KeyError:
                val = _UNFILLED
            if val is not _UNFILLED:
                out[name] = self.convert(val, info.types[i], (path, name))
            i += 1
        return _finish_typeddict(info, out, path)


def convert(obj, type, *, strict=True, from_attributes=False, dec_hook=None,
            builtin_types=None, str_keys=False):
    """Convert the input object to the specified type, or error accordingly.

    Parameters
    ----------
    obj: Any
        The object to convert.
    type: Type
        A Python type (in type annotation form) to convert the object to.
    strict: bool, optional
        Whether type coercion rules should be strict. Setting to False enables a
        wider set of coercion rules from string to non-string types for all values.
        Setting ``strict=False`` implies ``str_keys=True, builtin_types=None``.
        Default is True.
    from_attributes: bool, optional
        If True, input objects may be coerced to ``Struct``/``dataclass``/``attrs``
        types by extracting attributes from the input matching fields in the output
        type. One use case is converting database query results (ORM or otherwise)
        to msgspec structured types. Default is False.
    dec_hook: callable, optional
        An optional callback for handling decoding custom types.
    builtin_types: Iterable[type], optional
        Useful for wrapping other serialization protocols. An iterable of types to
        treat as additional builtin types.
    str_keys: bool, optional
        Whether to convert all object keys from strings.

    Returns
    -------
    Any
        The converted object."""
    out = _new(_Converter)
    out.from_attributes = bool(from_attributes)
    out.strict = bool(strict)
    out.builtin = 0
    if strict:
        out.str_keys = bool(str_keys)
        for t in _builtin_types(builtin_types, False):
            out.builtin |= _BUILTIN_FLAGS[t]
    else:
        out.str_keys = True
    out.hook = _check_hook(dec_hook, "dec_hook")
    return out.convert(obj, _type_node(type), None)
