"""What the __call__ of a function or method, the methods of builtin types and types.MethodType tell of themselves."""
class A:
    def m(self, a): return a
    def __call__(self): return 1
def f(): pass
a = A()
for x in (a.m.__call__, f.__call__, len.__call__, [].append.__call__, a.m.__call__.__call__, a.__call__, A.__call__):
    print(type(x).__name__, [n for n in ("__func__", "__code__", "__self__", "__name__", "__call__", "im_func", "__get__", "__wrapped__", "__defaults__", "__module__") if hasattr(x, n)])

print(a.m.__call__(3), a.m.__call__.__name__, a.m.__call__.__self__ == a.m)
print([hasattr(x, "__func__") for x in ([].append, {}.get, "".join, dict.fromkeys, len, a.m, A.m, A().__init__, "".__eq__)])
import types
m = types.MethodType(len, [1]); print(type(m).__name__, m(), hasattr(m, "__func__"))
print(repr(m), m.__func__ is len, m.__self__, hasattr(m, "__get__"))
