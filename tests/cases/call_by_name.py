"""Arguments given by name, straight to the parameters: order, defaults, positional-only, and all that is wrong."""
import functools


def tried(f):
    try:
        return f()
    except Exception as e:
        return type(e).__name__, str(e)


def plain(a, b, c=3, d=4): return a, b, c, d
def only(a, /, b, *, c, d=8): return a, b, c, d
def slash(a, b=2, /, c=3): return a, b, c
def names(a, b=1, **rest): return a, b, rest
def stars(a, *more, k=5): return a, more, k
def many(a, b, c, d, e, f, g, h, i, j, k, l=12, m=13): return a, b, c, d, e, f, g, h, i, j, k, l, m
def made(a, b=2):
    yield a
    yield b
def grown(a, bag=[]):
    bag.append(a)
    return bag


print(plain(1, b=2), plain(b=1, a=2), plain(d=1, c=2, b=3, a=4), plain(1, 2, d=5), plain(1, 2, 3, d=6), plain(1, d=2, b=3))
for f in (lambda: plain(1, a=2, b=3), lambda: plain(a=1), lambda: plain(1, 2, e=5), lambda: plain(1, 2, 3, 4, d=5), lambda: plain(1, 2, 3, 4, 5, a=5), lambda: plain(c=1), lambda: plain(1, b=2, cc=3)):
    print(tried(f))
print(only(1, 2, c=3), only(1, b=2, c=3, d=4), only(1, d=2, c=3, b=4))
for f in (lambda: only(a=1, b=2, c=3), lambda: only(1, 2), lambda: only(1, 2, d=1), lambda: only(1, 2, 3, c=1), lambda: only(1, c=2)):
    print(tried(f))
print(slash(1, c=5), slash(1, 2, c=5), tried(lambda: slash(1, b=5)), tried(lambda: slash(a=1, b=5, c=3)))
print(names(1, c=2, b=3), names(a=1, z=2), names(b=1, a=2), stars(1, k=2), stars(1, 2, 3, k=4), tried(lambda: stars(1, a=2)))
print(many(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, k=11), many(a=1, b=2, c=3, d=4, e=5, f=6, g=7, h=8, i=9, j=10, k=11, m=0))
print(list(made(b=1, a=2)), list(made(1, b=5)), grown(a=1), grown(a=2), grown(a=3, bag=[0]), grown(bag=[], a=9))


class C:
    def __init__(self, x, y=2): self.x, self.y = x, y
    def m(self, p, q=7): return self.x, self.y, p, q
    @classmethod
    def k(cls, p, q=8): return cls.__name__, p, q
    @staticmethod
    def s(p, q=9): return p, q
    def me(self, other, self_=0): return other, self_
    def __call__(self, a, b=0): return "called", a, b


class D(C):
    def __init__(self, x, *, z=0):
        super().__init__(x, y=z)
    def m(self, p, q=1):
        return "D", super().m(p, q=q), super().m(q=p, p=q)


c, d = C(1, y=5), D(3, z=4)
print(c.m(p=1), c.m(q=1, p=2), c.m(1, q=3), c.k(q=1, p=2), C.k(p=2), c.s(q=1, p=2), C.s(p=5), C.m(c, p=1), C.m(self=c, p=2), c.me(self_=1, other=2), c(1, b=2), c(b=1, a=2))
print(d.m(p=1), d.m(1, q=3), D.m(d, q=1, p=2))
b = c.m
print(b(p=1), b(1, q=2), b(q=5, p=6), tried(lambda: b(self=1, p=2)), tried(lambda: b(q=2)), tried(lambda: c.m(1, p=2)), tried(lambda: c.m(self=1, p=2)), tried(lambda: C(y=1)), tried(lambda: C(1, z=1)), tried(lambda: C.m(p=1)))
c.own = lambda p, q=0: ("own", p, q)
c.__dict__["m"] = lambda p, q=0: ("mine", p, q)
print(c.own(q=1, p=2), c.m(q=1, p=2), functools.partial(plain, 1, d=9)(b=2), functools.partial(plain, b=1)(a=2, b=3))
plain.__defaults__ = (30,)
print(tried(lambda: plain(1, b=2)), plain(1, b=2, c=3))
plain.__defaults__ = (20, 30, 40)
print(plain(a=1), plain(1, d=0))
only.__kwdefaults__ = {"c": "new"}
print(tried(lambda: only(1, b=2)), only(1, b=2, d=1))
only.__kwdefaults__["d"] = "too"
print(only(1, b=2))


def rebinds(a, b=[1], *, c=(2,)):
    old = a, b, c
    a = b = c = None
    return old


v = [5]
print(rebinds(b=v, a=v), rebinds(a=v, c=v), v, rebinds(a=1))
def order(x): print("arg", x, end=" "); return x
print(plain(d=order(1), a=order(2), c=order(3), b=order(4)))
