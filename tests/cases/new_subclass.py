# __new__ that makes an instance of a subclass: it is that class's __init__ that runs
class Shape:
    def __new__(cls, kind="square", *a): return object.__new__(Square if kind == "square" else Circle) if cls is Shape else object.__new__(cls)
    def __init__(self, *a): self.who = "shape"
class Square(Shape):
    def __init__(self, kind=None, side=1): super().__init__(); self.side = side; self.who += "+square"
class Circle(Shape): pass
class Other:
    def __new__(cls): return 5
    def __init__(self): print("never")
class N(int):
    def __new__(cls, v): return int.__new__(M if v > 9 else cls, v)
    def __init__(self, v): self.t = "n"
class M(N):
    def __init__(self, v): self.t = "m"
a = Shape("square", 4); print(type(a).__name__, a.who, a.side, vars(Shape("circle")), vars(Square("square", 3)), Other(), N(3).t, N(12).t, type(N(12)).__name__)
