import typing, collections.abc
from typing import *
def t(n, f):
    try: print(n, "->", repr(f()))
    except Exception as e: print(n, "ERR", type(e).__name__, e)
T, K, V = TypeVar("T"), TypeVar("K"), TypeVar("V", bound=int); P = ParamSpec("P"); Ts = TypeVarTuple("Ts"); AS = TypeVar("AS", str, bytes); C1 = TypeVar("C1", covariant=True)
t("forms", lambda: [Optional[int], Union[int, str], Union[int, None], Union[int], List[int], Dict[str, List[int]], Tuple[int, ...], Tuple[()], Callable[[int, str], bool], Callable[..., int], Literal[1, "a"], Annotated[int, "x"], ClassVar[int], Final[int], Type[int], Any, NoReturn, Iterable[int], Set[int], FrozenSet[int], DefaultDict[str, int], Deque[int], Awaitable[int], Generator[int, None, str], Pattern[str], IO[str]])
t("vars", lambda: [T, V, AS, P, Ts, C1, V.__bound__, AS.__constraints__, P.args, P.kwargs, T.__name__, T.__default__])
t("subst", lambda: [List[T][int], Dict[K, V][str, int], Callable[[T], K][int, str], Optional[T][int], Callable[P, T][[int, str], bool], list[T][int], dict[K, T][int, str], Union[T, int][str], Tuple[Unpack[Ts]][int, str], (list[T] | None)[int]])
t("origin", lambda: [get_origin(x) for x in (List[int], Optional[int], Union[int, str], Callable[[int], str], Literal[1], int, list[int], int | str, Annotated[int, 1], Generic[T], Generic)])
t("args", lambda: [get_args(x) for x in (List[int], Optional[int], Callable[[int], str], Callable[..., str], Literal[1, 2], int, dict[str, int], int | str, Annotated[int, 1], collections.abc.Callable[[int], str])])
t("abc", lambda: [collections.abc.Callable[[int], str], collections.abc.Iterable[int], collections.abc.Callable[P, T], collections.abc.Callable[[T], K][int, str]])
class Box(Generic[T]):
    def __init__(self, x: T): self.x = x
class IntBox(Box[int]): pass
class Two(Generic[K, V], Box[K]): pass
t("generic", lambda: [Box[int], Box[int](3).x, Box[int](3).__orig_class__, IntBox.__orig_bases__, IntBox.__mro__, Two.__parameters__, Two[int, str], Box[T][str], Box.__parameters__, get_original_bases(IntBox) if "get_original_bases" in dir(typing) else 0])
for f in (lambda: Box[int, str], lambda: Optional[1], lambda: List[int, str], lambda: Union[()], lambda: Generic[int], lambda: IntBox[int], lambda: isinstance([], List[int]), lambda: Any(), lambda: Dict[int], lambda: TypeVar("Q", int), lambda: Callable[int, str], lambda: type("X", (List[int], Generic[int]), {}), lambda: issubclass(int, Union[int, List[int]])): t("err", f)
t("isinstance", lambda: [isinstance(1, Union[int, str]), isinstance([], List), isinstance((), Sequence), isinstance({}, Mapping), isinstance(len, Callable), isinstance(1, Optional[str]), isinstance(3, Hashable), issubclass(int, SupportsInt), isinstance(1, SupportsIndex), isinstance("", SupportsInt)])
@runtime_checkable
class HasLen(Protocol):
    def __len__(self) -> int: ...
@runtime_checkable
class Named(Protocol):
    name: str
class NotRt(Protocol):
    def f(self): ...
class N1:
    name = "x"
class Impl(HasLen):
    def __len__(self): return 3
t("protocol", lambda: [isinstance([], HasLen), isinstance(3, HasLen), isinstance(N1(), Named), isinstance(3, Named), len(Impl()), issubclass(list, HasLen), HasLen._is_protocol, Impl._is_protocol])
t("notrt", lambda: isinstance(3, NotRt)); t("inst", lambda: HasLen())
class TD(TypedDict):
    a: int
    b: str
class TD2(TD, total=False):
    c: float
t("typeddict", lambda: [TD(a=1, b="x"), TD.__total__, TD2.__total__, sorted(TD2.__required_keys__), sorted(TD2.__optional_keys__), type(TD(a=1, b="2")), list(TD2.__annotations__), is_typeddict(TD), TypedDict("X", {"q": int})(q=1)])
t("tdinst", lambda: isinstance({}, TD))
class NT(NamedTuple):
    x: int
    y: str = "d"
    def total(self): return self.x + 1
t("namedtuple", lambda: [NT(1), NT(1, "z").y, NT._fields, NT._field_defaults, NT(4).total(), NamedTuple("Q", [("a", int), ("b", str)])(1, "x")])
UserId = NewType("UserId", int); t("newtype", lambda: [UserId(5), UserId.__name__, UserId.__supertype__, UserId, Optional[UserId]])
t("eq", lambda: [Optional[int] == Union[None, int], Union[int, str] == Union[str, int], hash(Optional[int]) == hash(Union[int, None]), Optional[int] == (int | None), Literal[1] == Literal[True], List[int] is List[int]])
t("fns", lambda: [cast(int, "x"), overload(lambda: 0) is not None, final(int) is int, assert_type(3, int), reveal_type.__name__]); t("never", lambda: assert_never(3))
@overload
def ov(x: int) -> int: ...
@overload
def ov(x: str) -> str: ...
def ov(x): return x
t("ov", lambda: ov(3)); t("fwd", lambda: [List["Box"], Optional["Box"], ForwardRef("Box"), ForwardRef("Box") == ForwardRef("Box")]); t("text", lambda: [Text, TYPE_CHECKING, AnyStr, Self, LiteralString, Never, Concatenate[int, P], TypeGuard[int], Required[int], NotRequired[str], ReadOnly[int], Unpack[Ts]])
