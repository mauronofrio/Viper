from dataclasses import dataclass, field, asdict, replace, astuple, FrozenInstanceError
from enum import Enum, IntEnum, auto, Flag, StrEnum, IntFlag
from typing import NamedTuple, Optional, ClassVar, Generic, TypeVar, Protocol
from abc import ABC, abstractmethod
@dataclass
class Pt:
    x: int
    y: int = 0
    tags: list = field(default_factory=list)
    total: ClassVar[int] = 5
    def norm(self): return self.x + self.y
a = Pt(1); b = Pt(1, tags=[]); a.tags.append(3); print(a, a == b, b == Pt(1), a.norm(), asdict(a), replace(a, y=9), astuple(b))
try: Pt()
except TypeError as e: print(e)
try: Pt(1, z=2)
except TypeError as e: print(e)
@dataclass(frozen=True, order=True)
class F:
    a: int
    b: str = "q"
print(F(1) < F(2), hash(F(1)) == hash(F(1)), {F(1): 2}[F(1)], sorted([F(3), F(1)]))
try: F(1).a = 3
except FrozenInstanceError as e: print(e)
@dataclass
class Child(Pt):
    z: int = 3
    def __post_init__(self): self.s = self.x + self.z
print(Child(1, 2), Child(1).s)
class Color(Enum):
    RED = 1; GREEN = 2; ALIAS = 1
    def low(self): return self.name.lower()
print(Color.RED, repr(Color.GREEN), Color(1), Color["GREEN"], Color.RED.value, Color.RED.low(), list(Color), Color.ALIAS is Color.RED, len(Color), Color.RED == 1, Color.RED in Color)
try: Color(9)
except ValueError as e: print(e)
class Pr(IntEnum): LO = 1; HI = auto()
print(Pr.HI > Pr.LO, Pr.HI + 1, Pr.HI, repr(Pr.HI), sorted([Pr.HI, Pr.LO]), f"{Pr.HI}", {Pr.LO: 1}[1])
class Pm(Flag): R = auto(); W = auto(); X = auto()
print(Pm.R | Pm.W, Pm.R in (Pm.R | Pm.W), bool(Pm.R & Pm.W), (Pm.R | Pm.X).value, repr(Pm.R | Pm.W))
class Sx(StrEnum): A = auto(); B = "bee"
print(Sx.A, Sx.B == "bee", Sx.B.upper(), repr(Sx.A))
class Planet(Enum):
    EARTH = (5.97, 6.37)
    def __init__(self, m, r): self.m = m; self.r = r
print(Planet.EARTH.m, Planet.EARTH.value, {Color.RED: "r"}[Color.RED])
class Nt(NamedTuple):
    a: int
    b: str = "d"
    def f(self): return self.a * 2
print(Nt(1), Nt(2, "x").f(), Nt(1)._fields, Nt(3) == (3, "d"))
class Shape(ABC):
    @abstractmethod
    def area(self): ...
    def desc(self): return f"area {self.area()}"
class Sq(Shape):
    def __init__(self, s): self.s = s
    def area(self): return self.s ** 2
print(Sq(3).desc())
try: Shape()
except TypeError as e: print(e)
T = TypeVar("T")
class Stack(Generic[T]):
    def __init__(self) -> None: self.i: list[T] = []
    def push(self, x: T) -> None: self.i.append(x)
s = Stack[int](); s.push(1); print(s.i)
