import typing
def first[T](xs: list[T]) -> T: return xs[0]
class Stack[T]:
    def __init__(self): self.i: list[T] = []
    def push(self, x: T) -> None: self.i.append(x)
    def pop(self) -> T: return self.i.pop()
    def conv[U](self, f: typing.Callable[[T], U]) -> list[U]: return [f(x) for x in self.i]
class Pair[K: int, V: (str, bytes) = str](Stack[K]): pass
type Num = int | float
type Tree[T] = dict[str, Tree[T]] | T
def show[T](x: T): return T.__name__, isinstance(T, typing.TypeVar)
def deco[**P, *Ts](f: typing.Callable[P, int], *a: *Ts) -> None: ...
s = Stack[int](); s.push(3); s.push(4); print(s.pop(), s.conv(str), first([7]), show(1))
print(Stack.__type_params__, Pair.__type_params__, first.__type_params__, deco.__type_params__, Stack.__orig_bases__, Pair.__orig_bases__, Pair.__mro__)
K, V = Pair.__type_params__; print(K.__bound__, V.__constraints__, V.__default__, K.has_default(), Pair[int])
print(Num, Num.__value__, type(Num).__name__, Tree.__type_params__, Tree[int], Tree.__value__, isinstance(3, Num.__value__))
print(first.__annotations__, Stack.push.__annotations__, deco.__annotations__)
def outer():
    class L[T]:
        def f(self, T): return T
        x: T
    return L().f(5), L.__annotations__
print(outer())
