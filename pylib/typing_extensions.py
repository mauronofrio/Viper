"""typing_extensions for compiled programs: the names exist and annotations accept them; nothing is checked."""
from typing import *
from typing import _Form
import typing
import functools
import warnings
from collections.abc import *
from inspect import get_annotations

ParamSpecArgs = ParamSpecKwargs = _Form("ParamSpecArgs")
Buffer = _Form("Buffer")
SupportsComplex = _Form("SupportsComplex")
Reader = _Form("Reader")
Writer = _Form("Writer")
TypeForm = _Form("TypeForm")
NoDefault = _Form("NoDefault")
NoExtraItems = _Form("NoExtraItems")
CapsuleType = _Form("CapsuleType")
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


class TypeAliasType:
    def __init__(self, name, value, *, type_params=()):
        self.__name__, self.__value__, self.__type_params__ = name, value, type_params

    def __repr__(self): return self.__name__
    def __getitem__(self, item): return self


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
def get_overloads(func): return []
def clear_overloads(): pass
def no_type_check_decorator(decorator): return decorator
def get_original_bases(cls, /): return cls.__dict__.get("__orig_bases__", cls.__bases__)
def is_protocol(tp, /): return isinstance(tp, type) and Protocol in tp.__bases__
def is_typeddict(tp): return isinstance(tp, type) and tp is not TypedDict and issubclass(tp, TypedDict)
def type_repr(value): return value.__qualname__ if isinstance(value, type) else repr(value)
