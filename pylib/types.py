import sys


def _g():
    yield 1


class _C:
    def _m(self): pass


FunctionType = LambdaType = type(_g)
GeneratorType = type(_g())
MethodType = type(_C()._m)
BuiltinFunctionType = BuiltinMethodType = type(len)
WrapperDescriptorType = MethodWrapperType = MethodDescriptorType = ClassMethodDescriptorType = type(len)
ModuleType = type(sys)
NoneType = type(None)
NotImplementedType = type(NotImplemented)
EllipsisType = type(...)


class CodeType: pass
class CoroutineType: pass
class AsyncGeneratorType: pass
class TracebackType: pass
class FrameType: pass
class GetSetDescriptorType: pass
class MemberDescriptorType: pass
class GenericAlias: pass
class UnionType: pass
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


def coroutine(f):
    return f
