from __future__ import annotations
import typing, dataclasses, collections.abc as cabc
from typing import *
class Node:
    val: int
    next: Optional[Node]
    kids: list[Node | None]
    cb: Callable[[int, str], cabc.Iterable[int]]
    lit: Literal["a", 1, -1, None]
    tup: tuple[int, ...]
def f(a: int, b: Node | None = None, *c: typing.Dict[str, "Node"]) -> tuple[Node, ...]: ...
print(Node.__annotations__, f.__annotations__); print(get_type_hints(Node)); print(get_type_hints(f))
@dataclasses.dataclass
class P:
    x: int
    c: ClassVar[int] = 1
print(dataclasses.fields(P)[0].type, get_type_hints(P))
def g(a: Missing): ...
try: get_type_hints(g)
except NameError as e: print(e)
print(get_type_hints(g, localns={"Missing": int}), typing.ForwardRef("list[int]"))
try: typing.ForwardRef("a b")
except SyntaxError as e: print("SyntaxError", e.args[0])
def h(x: Annotated[int, "m"]): ...
print(get_type_hints(h), get_type_hints(h, include_extras=True))
