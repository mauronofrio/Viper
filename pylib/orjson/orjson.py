"""The compiled half of orjson 3 (Copyright (c) ijl and contributors, MPL-2.0 or Apache-2.0 or MIT license), made for Viper: reading and writing are in runtime/ext_orjson.cpp."""
import datetime as _datetime
import enum as _enum
import json as _json
import sys as _sys
import uuid as _uuid

import _orj
from _orj import dumps, loads

__version__ = "0"

OPT_APPEND_NEWLINE = 1 << 10
OPT_INDENT_2 = 1
OPT_NAIVE_UTC = 1 << 1
OPT_NON_STR_KEYS = 1 << 2
OPT_OMIT_MICROSECONDS = 1 << 3
OPT_PASSTHROUGH_DATACLASS = 1 << 11
OPT_PASSTHROUGH_DATETIME = 1 << 9
OPT_PASSTHROUGH_SUBCLASS = 1 << 8
OPT_SERIALIZE_DATACLASS = 0
OPT_SERIALIZE_NUMPY = 1 << 4
OPT_SERIALIZE_UUID = 0
OPT_SORT_KEYS = 1 << 5
OPT_STRICT_INTEGER = 1 << 6
OPT_UTC_Z = 1 << 7

JSONEncodeError = TypeError


class JSONDecodeError(_json.JSONDecodeError):
    __module__ = "orjson"


class Fragment:
    __module__ = "orjson"
    __slots__ = ("_contents",)

    def __new__(cls, *args, **kwargs):
        if len(args) != 1 or kwargs:
            raise TypeError("orjson.Fragment() takes exactly 1 positional argument")
        self = object.__new__(cls)
        self._contents = args[0]
        return self

    def __init_subclass__(cls, **kwargs):
        raise TypeError("type 'orjson.Fragment' is not an acceptable base type")


def _fail(msg, doc, pos):
    raise JSONDecodeError(msg, doc, pos)


_SCALARS = {"float64", "float32", "float16", "int64", "int32", "int16", "int8", "uint64", "uint32", "uint16", "uint8", "bool", "bool_"}


def _numpy(obj):
    """What the writer has to know about an array or a number of numpy: see Writer::numpy."""
    np = _sys.modules.get("numpy")
    if np is None:
        return None
    t = type(obj)
    if t is np.ndarray:
        if not obj.flags["C_CONTIGUOUS"]:
            return "numpy array is not C contiguous; use ndarray.tolist() in default"
        if not obj.dtype.isnative:
            return "numpy array is not native-endianness"
        shape = obj.shape
    elif t.__module__ == "numpy" and t.__name__ in _SCALARS:
        shape = None
    else:
        return None
    dtype = obj.dtype
    kind = dtype.kind
    size = dtype.itemsize
    if shape == () or not (kind in "iu" or kind == "b" or kind == "f" and size <= 8):
        return "unsupported datatype in numpy array"
    return kind, size, shape, obj.tobytes()


if hasattr(_orj, "shared"):              # orjson and its copy meteorjson in one program
    Fragment, JSONDecodeError = _orj.shared
else:
    _orj.shared = Fragment, JSONDecodeError
    _orj.setup(_datetime.datetime, _datetime.date, _datetime.time, _uuid.UUID, _enum.EnumMeta, Fragment, JSONEncodeError, _datetime.timezone.utc, _numpy, _fail)
