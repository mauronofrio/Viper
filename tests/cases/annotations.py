import inspect, functools, typing, dataclasses
from typing import Optional, ClassVar, get_type_hints, List
x: int = 3
y: "str"
z: Optional[int] = None
class A:
    a: int
    b: str = "q"
    c: ClassVar[int] = 1
    d: "Later"
    def m(self, k: int, *r: str, w: float = 1.0, **o: bytes) -> "A": return self
    class In:
        e: list[int]
        def deep(self) -> None: ...
class Later: pass
class B(A):
    f: float
def f(p: int, /, q: List[int] = [], *, s: "Later" = None) -> Optional[str]:
    loc: undefined_name = 1
    return None
def g(a, b): pass
print(__annotations__); print(A.__annotations__, B.__annotations__, A.In.__annotations__, g.__annotations__)
print(f.__annotations__, A.m.__annotations__); print(get_type_hints(f), get_type_hints(A), get_type_hints(B)); print(get_type_hints(A.m))
print(inspect.signature(f), inspect.signature(A.m), inspect.signature(g)); print(inspect.signature(f).parameters["q"].annotation, inspect.signature(f).return_annotation, inspect.get_annotations(A))
print(inspect.getfullargspec(f))
@functools.wraps(f)
def w(*a): pass
print(w.__annotations__ == f.__annotations__, w.__name__, w.__qualname__, w.__module__)
@dataclasses.dataclass
class D:
    n: int
    s: str = "a"
    k: ClassVar[int] = 5
    l: list[int] = dataclasses.field(default_factory=list)
    i: dataclasses.InitVar[int] = 0
    _: dataclasses.KW_ONLY
    z: float = 1.5
    def __post_init__(self, i): self.n += i
print([(q.name, q.type) for q in dataclasses.fields(D)], D(1, i=2, z=3), sorted(get_type_hints(D)))
@functools.singledispatch
def sd(v): return "obj"
@sd.register
def _(v: int): return "int"
@sd.register
def _(v: list | tuple): return "seq"
print(sd(1), sd("x"), sd([]), sd(()))
def order(a: print("ann a") or int, b: print("ann b") or str = print("default b")) -> print("ret") or int: pass
f.__annotations__["new"] = 1; print(f.__annotations__["new"]); g.__annotations__ = {"a": int}; print(g.__annotations__)
try:
    def bad(a: nope): pass
except NameError as e: print(e)
