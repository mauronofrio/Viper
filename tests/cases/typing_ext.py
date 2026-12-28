import typing, sys
from typing import get_overloads, overload
@overload
def f(x: int) -> int: ...
@overload
def f(x: str) -> str: ...
def f(x): return x
print(len(get_overloads(f)), [g.__annotations__ for g in get_overloads(f)])
class Pt(typing.TypedDict, total=False):
    x: typing.Required[int]
    y: int
print(sorted(Pt.__required_keys__), sorted(Pt.__optional_keys__), typing.is_typeddict(Pt), typing.is_typeddict(dict))
class Pr(typing.Protocol):
    a: int
    def b(self): ...
print(typing.is_protocol(Pr), sorted(typing.get_protocol_members(Pr)), typing.is_protocol(int))
