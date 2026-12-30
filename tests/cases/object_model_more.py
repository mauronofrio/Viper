# Subclasses of super, classes that refuse subclasses, __class__ and __dict__ assigned.
import types
def t(f, *a):
    try: print(f(*a))
    except Exception as e: print(type(e).__name__, e)
class A:
    def meth(self, a): return "A(%r)" % a
    x = 1
class mysuper(super):
    def __init__(self, *args): return super(mysuper, self).__init__(*args)
class E(A):
    def meth(self, a): return "E(%r)" % a + mysuper(E, self).meth(a)
print(E().meth(5)); m = mysuper(E, E()); print(m.x, type(m).__name__, isinstance(m, super), m.__thisclass__, m.__self_class__, type(m.__self__).__name__, repr(m)[:30])
class S2(super):
    y = 3
    def hello(self): return self.meth(1), self.y
t(lambda: S2(E, E()).hello()); t(lambda: S2(E, 5))
class C:
    @classmethod
    def __new__(*args): return args
print(C(1, 2)); 
class D(C): pass
print(D(1, 2))
for base in (type(None), type(Ellipsis), type(NotImplemented), bool, range, slice, memoryview, types.FunctionType, types.MethodType, types.GeneratorType, types.CodeType, types.BuiltinFunctionType, types.MappingProxyType, types.FrameType, types.TracebackType, types.MemberDescriptorType, types.WrapperDescriptorType, type({}.keys()), type(iter([])), types.UnionType, types.CoroutineType, types.CellType):
    t(lambda: type("X", (base,), {}))
class N: pass
class L(list): pass
class SL: __slots__ = ("a", "b")
class SL2: __slots__ = ("a", "b")
class SL3: __slots__ = ("a", "c")
def setc(o, c): o.__class__ = c; return type(o).__name__
t(setc, N(), A); t(setc, N(), L); t(setc, N(), int); t(setc, L(), N); t(setc, 5, A); t(setc, SL(), SL2); t(setc, SL(), SL3); t(setc, SL(), N); t(setc, N(), SL); t(setc, N(), 5); t(setc, object(), N); t(setc, [], L); t(setc, N(), object)
def delc(o): del o.__class__
t(delc, N())
def setd(o, d): o.__dict__ = d; return o.__dict__
t(setd, N(), {"a": 1}); t(setd, N(), 5); t(setd, SL(), {}); t(setd, N(), [])




print(types.CapsuleType, isinstance(3, types.CapsuleType), show(types.CapsuleType) if "show" in globals() else "")
