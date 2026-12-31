"""The small objects of pydantic_core: the mark for values not given, arguments of a call, a default that exists."""
from ._errors import not_a, safe_repr


class PydanticUndefinedType:
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ()

    def __new__(cls):
        raise NotImplementedError('Creating instances of "UndefinedType" is not supported')

    @staticmethod
    def new():
        return PydanticUndefined

    def __repr__(self):
        return "PydanticUndefined"

    def __copy__(self):
        return self

    def __deepcopy__(self, _memo, /):
        return self

    def __reduce__(self):
        return "PydanticUndefined"


PydanticUndefined = object.__new__(PydanticUndefinedType)


class ArgsKwargs:
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_args", "_kwargs")
    __hash__ = None

    def __new__(cls, args, kwargs=None):
        if not isinstance(args, tuple):
            raise not_a(args, "tuple")
        if kwargs is not None and not isinstance(kwargs, dict):
            raise not_a(kwargs, "dict")
        self = object.__new__(cls)
        self._args = args
        self._kwargs = kwargs or None
        return self

    @property
    def args(self):
        return self._args

    @property
    def kwargs(self):
        return self._kwargs

    def __eq__(self, other):
        if not isinstance(other, ArgsKwargs):
            return NotImplemented
        return self._args == other._args and self._kwargs == other._kwargs

    def __repr__(self):
        a = safe_repr(self._args)
        return f"ArgsKwargs({a})" if self._kwargs is None else f"ArgsKwargs({a}, {safe_repr(self._kwargs)})"


class Some:
    """A value that is there, also when it is None."""
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_value",)
    __match_args__ = ("value",)

    def __new__(cls, value):
        self = object.__new__(cls)
        self._value = value
        return self

    @property
    def value(self):
        return self._value

    def __repr__(self):
        return f"Some({self._value!r})"

    @classmethod
    def __class_getitem__(cls, item, /):
        return cls
