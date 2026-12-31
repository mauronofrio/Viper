# typing_extensions: the package itself, not Viper's part of it
import typing_extensions as T, typing, inspect, sys
class A(T.TypedDict, closed=True):
    a: int
    b: T.NotRequired[str]
class B(T.TypedDict, extra_items=int, total=False):
    a: T.Required[int]; b: T.ReadOnly[str]
for c in (A, B):
    print(c, c.__name__, c.__required_keys__, c.__optional_keys__, c.__closed__, c.__extra_items__, c.__readonly_keys__, c.__total__, c.__annotations__, T.is_typeddict(c), c.__orig_bases__)
print(A(a=1, b='x'), T.get_type_hints(A), T.get_type_hints(B, include_extras=True))
C = T.TypedDict('C', {'x y': int}); print(C, C.__annotations__)
class P(T.Protocol):
    def f(self): ...
    x: int
print(T.is_protocol(P), sorted(T.get_protocol_members(P)))
@T.runtime_checkable
class Q(T.Protocol):
    def f(self): ...
class I:
    def f(self): pass
print(isinstance(I(), Q), isinstance(3, Q), issubclass(I, Q))
try: isinstance(3, P)
except TypeError as e: print(e)
@T.deprecated('old')
def f(): return 1
@T.deprecated('oldc')
class D:
    def __init__(self, a): self.a = a
import warnings
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter('always'); f(); print(D(3).a)
    print([(str(x.message), x.category.__name__) for x in w], f.__deprecated__, D.__deprecated__)
print(T.TypeForm[int], T.TypeIs[int], T.TypeGuard[int], T.Self, T.Never, T.LiteralString, T.NoDefault, T.NoExtraItems)
X = T.TypeAliasType('X', list[int]); print(X, X.__value__, X.__name__, type(X))
V = T.TypeVar('V', default=int); print(V, V.__default__, V.has_default(), T.ParamSpec('PP', default=[int]).__default__)
Y = T.TypeAliasType('Y', dict[str, V], type_params=(V,)); print(Y[int], Y[int].__args__, Y[int].__origin__, T.get_origin(Y[int]))
S = T.Sentinel('S'); print(S, repr(S), S | int, type(S))
print(T.get_args(T.Annotated[int, 3]), T.get_origin(T.Annotated[int, 3]), T.Literal[1, 1, 2], T.Doc('x'), T.get_annotations(A), T.get_original_bases(B))
class N(T.NamedTuple):
    a: int
    b: str = 'q'
print(N(1), N._field_defaults, T.get_overloads(f), T.Unpack[tuple[int]], T.Concatenate[int, ...], T.type_repr(int), T.Format.VALUE)
def g(x: 'int', *, y: 'T.List[A]' = None) -> 'A': ...
print(T.get_type_hints(g), T.evaluate_forward_ref(typing.ForwardRef('int')))
@T.override
def h(): ...
print(h.__override__, T.assert_type(3, int), T.final(I) is I, T.disjoint_base(I) is I)
print(len(T.__all__))
