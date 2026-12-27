import typing
from typing import *
K = TypeVar("K"); T = TypeVar("T")
class Box(Generic[K, T], MutableMapping[K, T]):
    def __init__(self): self.d = {}
    def __getitem__(self, k): return self.d[k]
    def __setitem__(self, k, v): self.d[k] = v
    def __delitem__(self, k): del self.d[k]
    def __iter__(self): return iter(self.d)
    def __len__(self): return len(self.d)
b = Box(); b["a"] = 1; print(b.get("a"), b.get("z", 0), list(b.items()), b.pop("a"), len(b), isinstance(b, typing.Mapping), b.setdefault("q", 5))
class Seq(Sequence[int]):
    def __getitem__(self, i): return [1, 2, 3][i]
    def __len__(self): return 3
print(2 in Seq(), list(reversed(Seq())), Seq().index(3), isinstance([], typing.Sequence), isinstance({}, typing.Sequence), isinstance(1, Hashable), isinstance([], Iterable), isinstance(len, typing.Callable))
class It(Iterator[int]):
    n = 0
    def __next__(self):
        self.n += 1
        if self.n > 3: raise StopIteration
        return self.n
print(list(It()), isinstance(It(), typing.Iterator))
d: DefaultDict[str, int] = typing.DefaultDict(int); d["x"] += 1; print(d["x"], typing.OrderedDict(a=1)["a"], typing.Counter("aab")["a"], typing.Deque([1, 2]).pop())
class Shape(Protocol):
    def area(self) -> float: ...
class Sq(Shape):
    def area(self): return 4
print(Sq().area(), cast(int, "x"))
A = Optional[int] | None; B = Mapping[str, int] | None; print(isinstance(1, int | str), isinstance(None, int | None), isinstance("", int | float))
