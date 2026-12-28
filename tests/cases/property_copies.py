# x.setter makes a copy of the property: both must be known to the cycle collector as objects of their own.
import gc


def make():
    class C:
        @property
        def x(self): return self._x
        @x.setter
        def x(self, v): self._x = v
        @x.deleter
        def x(self): del self._x
    c = C()
    c.x = 5
    return c.x


data = []
for i in range(3000):
    assert make() == 5
    data.append([i])
    if i % 100 == 0:
        gc.collect()
print(all(d == [i] for i, d in enumerate(data)))

p = property(lambda s: 1, None, None, "text")
q = p.setter(lambda s, v: None)
keep = [1, 2, 3]
del p
loop = [q]
loop.append(loop)
del q, loop
gc.collect()
print(keep)


class Named(property):
    pass


class D:
    @Named
    def y(self):
        "doc of y"
        return 7
    @y.setter
    def y(self, v): print("set", v)


D().y = 3
print(D().y, type(D.__dict__["y"]).__name__, D.y.__doc__, D.y.fset is not None, D.y.fdel)
