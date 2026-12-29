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
MethodWrapperType, ClassMethodDescriptorType = type((1).__add__), type(len)
ModuleType = type(sys)
NoneType = type(None)
NotImplementedType = type(NotImplemented)
EllipsisType = type(...)


class _AsyncGen(type):
    def __instancecheck__(cls, o): return type(o).__name__ == "async_generator"


CodeType, TracebackType, FrameType = _viper.inner_types
class AsyncGeneratorType(metaclass=_AsyncGen): pass
class GetSetDescriptorType: pass
class MemberDescriptorType: pass
GenericAlias = type(list[int])
UnionType = type(int | str)
CellType = _viper.cell_type


class SimpleNamespace:
    def __init__(self, mapping=(), /, **kw):
        for k, v in dict(mapping).items():
            setattr(self, k, v)
        for k, v in kw.items():
            setattr(self, k, v)

    def __repr__(self):
        return "namespace(" + ", ".join([f"{k}={v!r}" for k, v in self.__dict__.items()]) + ")"

    def __eq__(self, o):
        return isinstance(o, SimpleNamespace) and self.__dict__ == o.__dict__


class MappingProxyType:
    __slots__ = ("_m", "__weakref__")

    def __new__(cls, /, mapping):
        if not hasattr(type(mapping), "__getitem__") or isinstance(mapping, (list, tuple)):
            raise TypeError(f"mappingproxy() argument must be a mapping, not {type(mapping).__name__}")
        self = object.__new__(cls)
        self._m = mapping
        return self

    def __getitem__(self, key, /): return self._m[key]
    def __iter__(self): return iter(self._m)
    def __len__(self): return len(self._m)
    def __contains__(self, key, /): return key in self._m
    def __reversed__(self): return self._m.__reversed__()
    def __hash__(self): return hash(self._m)
    def get(self, key, default=None, /): return self._m.get(key, default)
    def keys(self): return self._m.keys()
    def values(self): return self._m.values()
    def items(self): return self._m.items()
    def copy(self): return self._m.copy()
    def __eq__(self, o, /): return self._m == (o._m if isinstance(o, MappingProxyType) else o)
    def __ne__(self, o, /): return self._m != (o._m if isinstance(o, MappingProxyType) else o)
    def __lt__(self, o, /): return self._m < o
    def __le__(self, o, /): return self._m <= o
    def __gt__(self, o, /): return self._m > o
    def __ge__(self, o, /): return self._m >= o
    def __or__(self, o, /): return self._m | (o._m if isinstance(o, MappingProxyType) else o)
    def __ror__(self, o, /): return (o._m if isinstance(o, MappingProxyType) else o) | self._m
    def __ior__(self, o, /): raise TypeError("'|=' is not supported by mappingproxy; use '|' instead")
    def __class_getitem__(cls, item, /): return GenericAlias(cls, item)
    def __str__(self): return str(self._m)
    def __repr__(self): return f"mappingproxy({self._m!r})"


MappingProxyType.__name__ = MappingProxyType.__qualname__ = "mappingproxy"
MappingProxyType.__module__ = "builtins"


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


def coroutine(func):
    """Make a generator function usable in `await`."""
    if not callable(func):
        raise TypeError("types.coroutine() expects a callable")
    if isinstance(func, FunctionType) and _viper.func_info(func)[6] == 2:
        return func

    def wrapped(*args, **kwargs):
        r = func(*args, **kwargs)
        return _viper.mark_awaitable(r) if isinstance(r, GeneratorType) else r
    wrapped.__name__, wrapped.__qualname__, wrapped.__wrapped__ = func.__name__, func.__qualname__, func
    return wrapped
