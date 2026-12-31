# inspect without source code and bytecode, which the program does not carry. What is plain Python in CPython's version is taken from there.
import _viper
import _annoteval
import abc
import builtins
import collections.abc
import enum
import functools
import itertools
import os
import re
import sys
import types
from collections import namedtuple, OrderedDict
from keyword import iskeyword
from operator import attrgetter
from types import ModuleType as _Module, FunctionType as _Function

CO_OPTIMIZED, CO_NEWLOCALS, CO_VARARGS, CO_VARKEYWORDS, CO_NESTED, CO_GENERATOR = 1, 2, 4, 8, 16, 32
CO_NOFREE, CO_COROUTINE, CO_ITERABLE_COROUTINE, CO_ASYNC_GENERATOR = 64, 128, 256, 512
TPFLAGS_IS_ABSTRACT = 1 << 20
GEN_CREATED, GEN_RUNNING, GEN_SUSPENDED, GEN_CLOSED = "GEN_CREATED", "GEN_RUNNING", "GEN_SUSPENDED", "GEN_CLOSED"
CORO_CREATED, CORO_RUNNING, CORO_SUSPENDED, CORO_CLOSED = "CORO_CREATED", "CORO_RUNNING", "CORO_SUSPENDED", "CORO_CLOSED"
AGEN_CREATED, AGEN_RUNNING, AGEN_SUSPENDED, AGEN_CLOSED = "AGEN_CREATED", "AGEN_RUNNING", "AGEN_SUSPENDED", "AGEN_CLOSED"
_object = object


def ismodule(object): return isinstance(object, _Module)


def isfunction(object): return isinstance(object, _Function)


def isawaitable(object): return iscoroutine(object) or _viper.is_awaitable(object) or hasattr(type(object), "__await__")


def isgetsetdescriptor(object): return isinstance(object, types.GetSetDescriptorType)
def ismemberdescriptor(object): return isinstance(object, types.MemberDescriptorType)


def getmodule(object, _filename=None):
    if ismodule(object):
        return object
    return sys.modules.get(getattr(object, "__module__", None))


def getfile(object):
    """The path the file would have next to the program; the file itself is not there."""
    if ismodule(object):
        if getattr(object, "__file__", None):
            return object.__file__
        raise TypeError(f"{object!r} is a built-in module")
    if isclass(object):
        path = getattr(sys.modules.get(object.__module__), "__file__", None)
        if path:
            return path
        if object.__module__ == "__main__":
            raise OSError("source code not available")
        raise TypeError(f"{object!r} is a built-in class")
    if ismethod(object):
        object = object.__func__
    if isfunction(object):
        object = object.__code__
    if istraceback(object):
        object = object.tb_frame
    if isframe(object):
        object = object.f_code
    if iscode(object):
        return object.co_filename
    raise TypeError(f"module, class, method, function, traceback, frame, or code object was expected, got {type(object).__name__}")


def getsourcefile(object):
    """The path of the file, which is not there, as for a program in an archive."""
    try:
        return getfile(object)      # a TypeError for what comes from no file
    except OSError:
        pass


def getsource(object): raise OSError("could not get source code")


def getsourcelines(object): raise OSError("could not get source code")


def getcomments(object): return None


def getmodulename(path):
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    return name[:-3] if name.endswith(".py") else name[:-4] if name.endswith((".pyc", ".pyw")) else None


def getframeinfo(frame, context=1):
    """The lines of the source are not there: code_context and index are None."""
    lineno = frame.tb_lineno if istraceback(frame) else frame.f_lineno
    frame = frame.tb_frame if istraceback(frame) else frame
    if not isframe(frame):
        raise TypeError("{!r} is not a frame or traceback object".format(frame))
    return Traceback(frame.f_code.co_filename, lineno, frame.f_code.co_name, None, None)


def stack(context=1): return getouterframes(sys._getframe(1), context)


def trace(context=1):
    exc = sys.exception()
    return getinnerframes(exc.__traceback__ if exc else None, context)


def currentframe(): return sys._getframe(1)


def _static_getmro(c): return _viper.class_mro(c)
def _get_dunder_dict_of_class(c): return _viper.class_dict(c)


def findsource(object): raise OSError("could not get source code")


def _shadowed_dict(klass):
    """What a class of the program has under the name __dict__, instead of the real one."""
    for entry in _static_getmro(klass):
        if entry is not type and entry is not object and "__dict__" in (d := _get_dunder_dict_of_class(entry)) and type(d["__dict__"]) is not types.GetSetDescriptorType:
            return d["__dict__"]
    return _sentinel


def _class_params(c):
    import _signatures
    return _signatures.find(c.__name__ if c.__module__ == "builtins" else f"{c.__module__}.{c.__name__}")


def _signature_fromstr(cls, obj, s, skip_bound_arg=True):
    import _signatures
    out, kind = [], Parameter.POSITIONAL_OR_KEYWORD
    for text in s.split(", ") if s else ():
        if text == "/":
            out = [p.replace(kind=Parameter.POSITIONAL_ONLY) for p in out]
        elif text == "*":
            kind = Parameter.KEYWORD_ONLY
        else:
            text, given, default = text.partition("=")
            stars = len(text) - len(text.lstrip("*"))
            out.append(Parameter(text[stars:], (kind, Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD)[stars], default=_signatures.DEFAULTS[default] if given else Parameter.empty))
            if stars == 1:
                kind = Parameter.KEYWORD_ONLY
    return cls(out[1:] if skip_bound_arg and out and out[0].name in ("self", "type") and getattr(obj, "__self__", None) is not None else out)


def _signature_from_builtin(cls, func, skip_bound_arg=True):
    if func is _object:
        return cls()
    import _signatures
    name, me, owner = getattr(func, "__name__", ""), getattr(func, "__self__", None), getattr(func, "__objclass__", None)
    if owner is None and me is not None and not ismodule(me):
        owner = me if isinstance(me, type) else type(me)
    params = None
    for c in owner.__mro__ if owner else (None,):
        if c is None:
            module = getattr(func, "__module__", None) or "builtins"
            params = _signatures.find(name if module == "builtins" else f"{module}.{name}")
        elif c.__module__ == "builtins":
            params = _signatures.find(f"{c.__name__}.{name}")
        if params is not None:
            return _signature_fromstr(cls, func, params)
    raise ValueError("no signature found for builtin {!r}".format(func))


_cpython_ = """
isclass ismethod ismethoddescriptor isdatadescriptor _has_code_flag isgeneratorfunction _is_coroutine_mark _has_coroutine_mark markcoroutinefunction
iscoroutinefunction isasyncgenfunction isasyncgen isgenerator iscoroutine istraceback isframe iscode isbuiltin ismethodwrapper isroutine isabstract
get_annotations _getmembers getmembers getmembers_static Attribute classify_class_attrs getmro unwrap indentsize _findclass _finddoc getdoc cleandoc getabsfile
ClassFoundException EndOfBlock walktree getclasstree Arguments getargs FullArgSpec getfullargspec ArgInfo formatannotation formatannotationrelativeto formatargvalues
_missing_arguments _too_many getcallargs _Traceback Traceback getlineno _FrameInfo FrameInfo getouterframes getinnerframes
_sentinel _check_instance _check_class getattr_static getgeneratorstate getcoroutinestate getasyncgenstate
getgeneratorlocals getcoroutinelocals getasyncgenlocals getargvalues
_NonUserDefinedCallables _signature_get_user_defined_method _signature_get_partial _signature_bound_method _signature_is_builtin _signature_is_functionlike
_signature_from_function _descriptor_get _signature_from_callable _void _empty _ParameterKind _POSITIONAL_ONLY _POSITIONAL_OR_KEYWORD _VAR_POSITIONAL _KEYWORD_ONLY _VAR_KEYWORD
Parameter BoundArguments Signature signature BufferFlags __all__
"""

__all__ = [n for n in __all__ if n in globals()]
