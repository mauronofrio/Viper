# the same source line sees different classes and shapes: cached attribute positions must stay right
class A:
    def __init__(self, x): self.x = x; self.y = "Ay"
class B:
    def __init__(self, x): self.y = "By"; self.x = x
class P:
    @property
    def x(self): return "prop"
    y = "class y"
class S:
    __slots__ = ("x", "y")
    def __init__(self): self.x = 1; self.y = 2
class G:
    y = 0
    def __getattr__(self, n): return "dyn " + n
def read(o): return o.x, o.y
objs = [A(1), B(2), P(), S(), G(), A(3)]
for _ in range(3): print([read(o) for o in objs])
a = A(5); print(read(a)); del a.x
try: read(a)
except AttributeError as e: print(e)
a.x = 6; print(read(a), list(a.__dict__)); a.__dict__["x"] = 7; print(read(a)); a.x = 8; print(a.__dict__, read(a))
def write(o, v): o.x = v; return o.x
class Chk:
    def __setattr__(self, n, v): object.__setattr__(self, n, v * 2)
class Ro:
    @property
    def x(self): return self._x
    @x.setter
    def x(self, v): self._x = v + 100
class D:
    def __get__(self, o, t=None): return "get"
    def __set__(self, o, v): print("set", v)
class E: x = D()
for o in (A(0), Chk(), Ro(), E(), A(1), Chk(), Ro(), E()): print(write(o, 5))
a = A(1); print(write(a, 1), read(a))
A.x = property(lambda self: "late"); print(read(a))         # changing the class invalidates the cache
try: write(a, 2)
except AttributeError as e: print("no setter")
del A.x; print(read(a), write(a, 3)); a.__class__ = B; print(read(a), type(a).__name__)
A.__setattr__ = lambda self, n, v: None; b = A.__new__(A); b.__dict__["x"] = 1; print(write(b, 9))
class Old:
    def __init__(self, n):
        self.a = n
        if n % 2: self.b = n
        self.c = n
        self.a = self.a + 1
for i in range(4): print(sorted(vars(Old(i)).items()))
def make(i):
    class T:
        def __init__(self): self.p, self.q = (i, 0)
    return T()
print([make(i).p for i in range(50)] == list(range(50)))
class Ex(Exception): pass
e = Ex(1); e.args = (2, 3); e.info = "i"; print(e.args, e.info, e)
class Node:
    def __init__(self, v): self.v = v; self.next = None
    def __del__(self): dead.append(self.v)
dead = []; n = Node(1); n.next = Node(2); n.next = None; print(dead); n = None; print(dead)
