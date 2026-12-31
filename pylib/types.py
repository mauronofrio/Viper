import sys

import _viper


def _g():
    yield 1


class _C:
    def _m(self): pass


FunctionType = LambdaType = type(_g)
async def _co(): pass


_c = _co()
CoroutineType = type(_c)
_c.close()
GeneratorType = type(_g())
MethodType = type(_C()._m)
BuiltinFunctionType = BuiltinMethodType = type(len)
WrapperDescriptorType, MethodDescriptorType = type(int.__add__), type(str.upper)
MethodWrapperType, ClassMethodDescriptorType = type((1).__add__), type(dict.__dict__["fromkeys"])
ModuleType = type(sys)
NoneType = type(None)
NotImplementedType = type(NotImplemented)
EllipsisType = type(...)


class _AsyncGen(type):
    def __instancecheck__(cls, o): return type(o).__name__ == "async_generator"


CodeType, TracebackType, FrameType = _viper.inner_types
class AsyncGeneratorType(metaclass=_AsyncGen): pass
class _Capsule(type):
    def __instancecheck__(cls, o): return type(o).__name__ == "PyCapsule"


class CapsuleType(metaclass=_Capsule):          # made by modules in C only
    def __new__(cls, *args, **kwargs): raise TypeError("cannot create 'PyCapsule' instances")


CapsuleType.__name__ = CapsuleType.__qualname__ = "PyCapsule"
CapsuleType.__module__ = "builtins"
class _Slot: __slots__ = ("a",)
GetSetDescriptorType = type(type("_Open", (), {}).__dict__["__dict__"])
MemberDescriptorType = type(_Slot.a)
GenericAlias = type(list[int])
UnionType = type(int | str)
CellType = _viper.cell_type


class SimpleNamespace:
    def __init__(self, /, *args, **kwargs):
        if len(args) > 1:
            raise TypeError(f"{type(self).__name__} expected at most 1 argument, got {len(args)}")
        if args:
            given = args[0] if type(args[0]) is dict else dict(args[0])
            for k in given:
                if not isinstance(k, str):
                    raise TypeError("keywords must be strings")
            self.__dict__.update(given)
        self.__dict__.update(kwargs)

    def __repr__(self):
        name = "namespace" if type(self) is SimpleNamespace else type(self).__name__
        if id(self) in _shown:
            return name + "(...)"
        _shown.append(id(self))
        try:
            return name + "(" + ", ".join([f"{k}={v!r}" for k, v in self.__dict__.items() if isinstance(k, str) and k]) + ")"
        finally:
            _shown.pop()

    def __eq__(self, o): return self.__dict__ == o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __ne__(self, o): return self.__dict__ != o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __lt__(self, o): return self.__dict__ < o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __le__(self, o): return self.__dict__ <= o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __gt__(self, o): return self.__dict__ > o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __ge__(self, o): return self.__dict__ >= o.__dict__ if issubclass(type(o), SimpleNamespace) else NotImplemented
    def __reduce__(self): return type(self), (), self.__dict__

    def __replace__(self, /, **changes):
        new = type(self)()
        new.__dict__.update(self.__dict__)
        new.__dict__.update(changes)
        return new


_shown = []
MappingProxyType = type(object.__dict__)


class DynamicClassAttribute:
    """Route attribute access on a class to __getattr__.

    This is a descriptor, used to define attributes that act differently when
    accessed through an instance and through a class.  Instance access remains
    normal, but access to an attribute through a class will be routed to the
    class's __getattr__ method; this is done by raising AttributeError.

    This allows one to have properties active on an instance, and have virtual
    attributes on the class with the same name.  (Enum used this between Python
    versions 3.4 - 3.9 .)

    Subclass from this to use a different method of accessing virtual attributes
    and still be treated properly by the inspect module. (Enum uses this since
    Python 3.10 .)

    """
    def __init__(self, fget=None, fset=None, fdel=None, doc=None):
        self.fget = fget
        self.fset = fset
        self.fdel = fdel
        # next two lines make DynamicClassAttribute act the same as property
        self.__doc__ = doc or fget.__doc__
        self.overwrite_doc = doc is None
        # support for abstract methods
        self.__isabstractmethod__ = bool(getattr(fget, '__isabstractmethod__', False))

    def __get__(self, instance, ownerclass=None):
        if instance is None:
            if self.__isabstractmethod__:
                return self
            raise AttributeError()
        elif self.fget is None:
            raise AttributeError("unreadable attribute")
        return self.fget(instance)

    def __set__(self, instance, value):
        if self.fset is None:
            raise AttributeError("can't set attribute")
        self.fset(instance, value)

    def __delete__(self, instance):
        if self.fdel is None:
            raise AttributeError("can't delete attribute")
        self.fdel(instance)

    def getter(self, fget):
        fdoc = fget.__doc__ if self.overwrite_doc else None
        result = type(self)(fget, self.fset, self.fdel, fdoc or self.__doc__)
        result.overwrite_doc = self.overwrite_doc
        return result

    def setter(self, fset):
        result = type(self)(self.fget, fset, self.fdel, self.__doc__)
        result.overwrite_doc = self.overwrite_doc
        return result

    def deleter(self, fdel):
        result = type(self)(self.fget, self.fset, fdel, self.__doc__)
        result.overwrite_doc = self.overwrite_doc
        return result


def new_class(name, bases=(), kwds=None, exec_body=None):
    """Create a class object dynamically using the appropriate metaclass."""
    resolved_bases = resolve_bases(bases)
    meta, ns, kwds = prepare_class(name, resolved_bases, kwds)
    if exec_body is not None:
        exec_body(ns)
    if resolved_bases is not bases:
        ns['__orig_bases__'] = bases
    return meta(name, resolved_bases, ns, **kwds)

def resolve_bases(bases):
    """Resolve MRO entries dynamically as specified by PEP 560."""
    new_bases = list(bases)
    updated = False
    shift = 0
    for i, base in enumerate(bases):
        if isinstance(base, type):
            continue
        if not hasattr(base, "__mro_entries__"):
            continue
        new_base = base.__mro_entries__(bases)
        updated = True
        if not isinstance(new_base, tuple):
            raise TypeError("__mro_entries__ must return a tuple")
        else:
            new_bases[i+shift:i+shift+1] = new_base
            shift += len(new_base) - 1
    if not updated:
        return bases
    return tuple(new_bases)

def prepare_class(name, bases=(), kwds=None):
    """Call the __prepare__ method of the appropriate metaclass.

    Returns (metaclass, namespace, kwds) as a 3-tuple

    *metaclass* is the appropriate metaclass
    *namespace* is the prepared class namespace
    *kwds* is an updated copy of the passed in kwds argument with any
    'metaclass' entry removed. If no kwds argument is passed in, this will
    be an empty dict.
    """
    if kwds is None:
        kwds = {}
    else:
        kwds = dict(kwds) # Don't alter the provided mapping
    if 'metaclass' in kwds:
        meta = kwds.pop('metaclass')
    else:
        if bases:
            meta = type(bases[0])
        else:
            meta = type
    if isinstance(meta, type):
        # when meta is a type, we first determine the most-derived metaclass
        # instead of invoking the initial candidate directly
        meta = _calculate_meta(meta, bases)
    if hasattr(meta, '__prepare__'):
        ns = meta.__prepare__(name, bases, **kwds)
    else:
        ns = {}
    return meta, ns, kwds

def _calculate_meta(meta, bases):
    """Calculate the most derived metaclass."""
    winner = meta
    for base in bases:
        base_meta = type(base)
        if issubclass(winner, base_meta):
            continue
        if issubclass(base_meta, winner):
            winner = base_meta
            continue
        # else:
        raise TypeError("metaclass conflict: "
                        "the metaclass of a derived class "
                        "must be a (non-strict) subclass "
                        "of the metaclasses of all its bases")
    return winner


def get_original_bases(cls, /):
    """The bases as written, before `__mro_entries__`."""
    try:
        return cls.__dict__.get("__orig_bases__", cls.__bases__)
    except AttributeError:
        raise TypeError(
            f"Expected an instance of type, not {type(cls).__name__!r}"
        ) from None


def _update(new, old):       # functools.wraps
    for x in "__module__", "__name__", "__qualname__", "__doc__":
        try:
            setattr(new, x, getattr(old, x))
        except AttributeError:
            pass
    new.__dict__.update(getattr(old, "__dict__", {}))
    new.__wrapped__ = old


_cpython_ = """_GeneratorWrapper"""


def coroutine(func):
    """Make a generator function usable in `await`."""
    if not callable(func):
        raise TypeError("types.coroutine() expects a callable")
    kind = _viper.func_info(func)[6] if isinstance(func, FunctionType) else 0
    if kind == 2:
        return func

    def wrapped(*args, **kwargs):
        r = func(*args, **kwargs)
        if kind == 1:
            return _viper.mark_awaitable(r)
        if type(r) is CoroutineType or type(r) is GeneratorType and _viper.is_awaitable(r):
            return r
        if type(r) is not GeneratorType:
            import _collections_abc
            if not isinstance(r, _collections_abc.Generator) or isinstance(r, _collections_abc.Coroutine):
                return r
        return _GeneratorWrapper(r)
    _update(wrapped, func)
    if isinstance(func, FunctionType) and _viper.func_info(func)[6] == 1:
        _viper.coroutine_code(wrapped, func.__code__)
    return wrapped


__all__ = [n for n in globals() if n[:1] != "_" and n != "sys"]
