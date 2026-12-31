"""pydantic_core without its half in Rust."""
from ._base import ArgsKwargs, PydanticUndefined, PydanticUndefinedType, Some
from ._build import RECURSION_LIMIT as _recursion_limit
from ._dates import TzInfo
from ._errors import (PydanticCustomError, PydanticKnownError, PydanticOmit, PydanticSerializationError, PydanticSerializationUnexpectedValue,
                      PydanticUseDefault, SchemaError, ValidationError, list_all_errors)
from ._json import JsonError, parse, partial_mode
from . import _schema_gather
from ._serializers import SchemaSerializer, to_json, to_jsonable_python
from ._url import MultiHostUrl, Url
from ._validators import SchemaValidator

__version__ = "2.50.5"
build_profile = "release"
build_info = "profile=release pgo=false"


def from_json(data, *, allow_inf_nan=True, cache_strings="all", allow_partial=False):
    if isinstance(data, str):
        data = data.encode()
    elif isinstance(data, (bytes, bytearray)):
        data = bytes(data)
    else:
        raise TypeError("Expected bytes, bytearray or str")
    partial = partial_mode(allow_partial)
    try:
        return parse(data, allow_inf_nan, partial)
    except JsonError as e:
        x = ValueError(e.describe(data))
    raise x
