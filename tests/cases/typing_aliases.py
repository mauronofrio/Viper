# Aliases of collections.abc and typing with parameters, unions, pickling, and Any.
import collections.abc, copy, pickle, types, typing, weakref
from typing import Any, Callable, Concatenate, Generic, List, ParamSpec, Tuple, TypeVar, TypeVarTuple, Union, get_args, get_type_hints
def show(label, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(label, type(e).__name__, str(e)[:120])
    else: print(label, r)
T, T1, T2 = TypeVar("T"), TypeVar("T1"), TypeVar("T2"); P, P2 = ParamSpec("P"), ParamSpec("P2"); Ts = TypeVarTuple("Ts")
print(T.__module__, P.__module__, Ts.__module__, type(T).__module__, type(P).__module__, type(P).__name__, type(P.args).__module__)
C = collections.abc.Callable
for x in (lambda: C[P, T], lambda: C[Concatenate[int, P], T], lambda: C[P, T][[int, str], bool], lambda: C[[int, T], T2][str, bytes], lambda: C[..., T][int], lambda: C[[T], T] | None, lambda: None | C[[int], str], lambda: C | T, lambda: T | C, lambda: C[[int], str] | C, lambda: Callable[P, T] | int, lambda: List["C2"], lambda: List[list["C2"]], lambda: C[int, str], lambda: C[[int]]):
    show("alias", x)
a = C[[int, str], bool]; print(a.__origin__, a.__args__, a == C[[int, str], bool], hash(a) == hash(C[[int, str], bool]), weakref.ref(a)() is a, copy.copy(a) == a, pickle.loads(pickle.dumps(a)) == a, get_args(a), get_args(C[P, int]), isinstance(a, types.GenericAlias))
print([pickle.loads(pickle.dumps(v)) is v for v in (T, P, Ts)], copy.copy(T) is T, copy.deepcopy(P) is P)
print(Any, repr(Any), Any | int, isinstance(Any, type)); show("Any()", Any); show("Any()", lambda: type(Any)()); show("isinstance", isinstance, 5, Any); show("issubclass", issubclass, int, Any); show("instance", isinstance, 5, List[int])
class Sub(Any): pass
print(Sub, type(Sub()).__name__, isinstance(Sub(), Any) if False else "")
class G(Generic[T1, T2]): pass
class V(Generic[T1, *Ts]): pass
for x in (lambda: G[int, T], lambda: G[T, T][str], lambda: V[int, *tuple[T2, ...]], lambda: tuple[T1, *tuple[T2, ...]][int, str], lambda: Tuple[T1, *tuple[T2, ...]][int, str], lambda: V[T1, *tuple[T2, ...]][int, str], lambda: V[*tuple[T1, ...], T2][int, str], lambda: V[int, *Ts][str, bool], lambda: list[T][int], lambda: dict[T, list[T2]][int, str], lambda: G[int]): show("subst", x)
class Hints:
    x: "int"
    y: List["Hints"]
    def f(self, a: "Hints", b: C[P, int] = None) -> "typing.Optional[str]": pass
print(get_type_hints(Hints), get_type_hints(Hints.f))
def fin():
    class W:
        def __setattr__(self, n, v): raise AttributeError
        __final__ = "can't set me"
    return typing.final(W()).__final__
show("final", fin)
