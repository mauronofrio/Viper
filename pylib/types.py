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
WrapperDescriptorType = MethodWrapperType = MethodDescriptorType = ClassMethodDescriptorType = type(len)
ModuleType = type(sys)
NoneType = type(None)
NotImplementedType = type(NotImplemented)
EllipsisType = type(...)


class _AsyncGen(type):
    def __instancecheck__(cls, o): return type(o).__name__ == "async_generator"


class CodeType: pass
class AsyncGeneratorType(metaclass=_AsyncGen): pass
class TracebackType: pass
class FrameType: pass
class GetSetDescriptorType: pass
class MemberDescriptorType: pass
GenericAlias = type(list[int])
UnionType = type(int | str)
class CellType: pass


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
    def __init__(self, m): self._m = m
    def __getitem__(self, k): return self._m[k]
    def __iter__(self): return iter(self._m)
    def __len__(self): return len(self._m)
    def __contains__(self, k): return k in self._m
    def get(self, k, d=None): return self._m.get(k, d)
    def keys(self): return self._m.keys()
    def values(self): return self._m.values()
    def items(self): return self._m.items()
    def copy(self): return self._m.copy()
    def __eq__(self, o): return self._m == (o._m if isinstance(o, MappingProxyType) else o)
    def __repr__(self): return f"mappingproxy({self._m!r})"


class DynamicClassAttribute(property):
    pass


def new_class(name, bases=(), kwds=None, exec_body=None):
    ns = {}
    if exec_body is not None:
        exec_body(ns)
    return type(name, tuple(bases), ns)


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
