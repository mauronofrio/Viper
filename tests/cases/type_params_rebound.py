import typing
class M(type):
    def __new__(m, n, b, ns, **k):
        print(n, sorted(k for k in ns if not k.startswith('__')), ns.get('__annotations__')); return super().__new__(m, n, b, ns)
class A[T](metaclass=M):
    type T = int
    t: 'T'
    u: T
    x = T
    def f(self) -> T: return T
print(A.T, A.x, A.__type_params__, A.u if hasattr(A, 'u') else A.__annotations__, A().f())
class B[T]:
    T = str
    y = T
    def g(self): return T
print(B.T, B.y, B().g(), B.__type_params__)
class P[Item]: items: list[Item]
I = P.__type_params__[0]
print({I: 'Item'}.get(P.__annotations__['items'].__args__[0]), list['Item'], type(list['Item'].__args__[0]), list[I]['Item'], typing.get_args(list[I]))
print({I: 1}[I], hash(I) == hash(P.__annotations__['items'].__args__[0]), I is P.__annotations__['items'].__args__[0])
class S1(B[int]): pass
print(S1.__type_params__, int.__type_params__, '__type_params__' in vars(B), getattr(S1(), '__type_params__', 'none'), B().__type_params__)
S1.__type_params__ = (1,); print(S1.__type_params__)
