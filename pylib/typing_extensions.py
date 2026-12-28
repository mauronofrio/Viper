"""typing_extensions for compiled programs: everything of typing, plus what only the extension has."""
from typing import *
from typing import is_protocol, get_protocol_members, no_type_check_decorator, get_overloads, clear_overloads, ParamSpecArgs, ParamSpecKwargs, NoDefault, TypeAliasType, get_type_hints, _SpecialForm, _type_check, _alias
import abc
import typing
import functools
import warnings
from collections.abc import *
from inspect import get_annotations

from collections.abc import Buffer
from typing import _TypedDictMeta


class _Named:
    def __init__(self, name): self._name = name
    def __repr__(self): return "typing_extensions." + self._name
    def __getitem__(self, item): return self
    def __or__(self, other): return Union[self, other]
    def __ror__(self, other): return Union[other, self]


TypeForm = _Named("TypeForm")
NoExtraItems = _Named("NoExtraItems")
CapsuleType = _Named("CapsuleType")


@runtime_checkable
class Reader(Protocol[TypeVar("T_co", covariant=True)]):
    @abc.abstractmethod
    def read(self, size=..., /): ...


@runtime_checkable
class Writer(Protocol[TypeVar("T_contra", contravariant=True)]):
    @abc.abstractmethod
    def write(self, data, /): ...


runtime = runtime_checkable
IntVar = TypeVar


class Sentinel:
    def __init__(self, name, repr=None):
        self._name, self._repr = name, repr or f"<{name}>"

    def __repr__(self): return self._repr


sentinel = Sentinel


class Doc:
    def __init__(self, documentation, /): self.documentation = documentation
    def __repr__(self): return f"Doc({self.documentation!r})"
    def __hash__(self): return hash(self.documentation)
    def __eq__(self, other): return self.documentation == other.documentation if isinstance(other, Doc) else NotImplemented


class deprecated:
    def __init__(self, message, /, *, category=DeprecationWarning, stacklevel=1):
        self.message, self.category, self.stacklevel = message, category, stacklevel

    def __call__(self, arg, /):
        message, category, level = self.message, self.category, self.stacklevel
        if category is None or isinstance(arg, type):
            arg.__deprecated__ = message
            return arg

        @functools.wraps(arg)
        def wrapper(*args, **kwargs):
            warnings.warn(message, category, stacklevel=level + 1)
            return arg(*args, **kwargs)

        wrapper.__deprecated__ = message
        return wrapper


def disjoint_base(cls): return cls
def get_original_bases(cls, /): return cls.__dict__.get("__orig_bases__", cls.__bases__)
def type_repr(value): return value.__qualname__ if isinstance(value, type) else repr(value)
