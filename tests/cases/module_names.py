"""Names of modules, asked in every way: written, called, used as a context, missing, changed, deleted, given by __getattr__."""
import math
import sys
import types


def show(f):
    try:
        print(f())
    except Exception as e:
        print(type(e).__name__, e)


me = sys.modules[__name__]
late = 1
def here(*a, k=2): return a, k


class Ctx:
    def __enter__(self): return "in"
    def __exit__(self, *a): print("out")


for i in range(3):
    print(me.late, me.here(i), me.here(i, k=i), math.sqrt(i * 4), math.pi > 3)
    late += 1
    me.late += 1
show(lambda: me.nothing)
show(lambda: me.nothing())
show(lambda: math.nothing(1))
me.nothing = lambda: "now"
show(lambda: me.nothing())
show(lambda: nothing())
del me.nothing
show(lambda: me.nothing())
del here
show(lambda: me.here(1))
with me.Ctx() as c:
    print(c)
m = types.ModuleType("m", "doc")
show(lambda: m.x)
m.x = 5
show(lambda: m.x)
m.f = lambda *a, **k: (a, k)
show(lambda: m.f(1, b=2))
m.__getattr__ = lambda name: name * 2
show(lambda: (m.y, m.x, hasattr(m, "z"), m.__name__, m.__doc__))
show(lambda: m.y())
del m.x
show(lambda: m.x)


class Own(types.ModuleType):
    kind = "own"

    @property
    def p(self): return self.__name__

    def f(self): return "f of", self.__name__


o = Own("o")
o.g = lambda: "g"
show(lambda: (o.kind, o.p, o.f(), o.g()))


# Functions called without their keyword-only parameters, and generators
def a(x, y=2, *, k=3, j=4): return x, y, k, j
def b(x, *, k): return x, k
def g(x, y=2, *, k=3): yield x; yield y; yield k
for _ in range(2):
    show(lambda: (a(1), a(1, 5), a(1, j=0), a(x=9)))
    show(lambda: a())
    show(lambda: a(1, 2, 3))
    show(lambda: b(1))
    show(lambda: (list(g(1)), list(g(1, 1)), g(0).__name__, g(0).__qualname__))
    show(lambda: g())
a.__kwdefaults__["k"] = "new"
show(lambda: a(1))
a.__kwdefaults__ = {"j": 1}
show(lambda: a(1))
a.__defaults__ = None
show(lambda: a(1, k=1))
b.__kwdefaults__ = {"k": 7}
show(lambda: b(1))
g.__name__ = "named"
show(lambda: (g(1).__name__, list(g(1))))
