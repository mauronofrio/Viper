import copy
import functools
import pickle
from functools import cache, cached_property, cmp_to_key, lru_cache, partial, partialmethod, reduce, singledispatch, singledispatchmethod, total_ordering, wraps


def f(a, b=2, *, c=3): return a, b, c


p = partial(f, 1, c=9)
print(p(), p(5), p.args, p.keywords, partial(p, 7).args, partial(p, 7).func is f)
print(repr(partial(int, base=2)), partial(int, base=2)("101"))
for bad in (lambda: partial(), lambda: partial(3), lambda: reduce(f, []), lambda: reduce(f, 5)):
    try:
        bad()
    except TypeError as e:
        print(e)
print(pickle.loads(pickle.dumps(partial(int, base=2)))("11"), copy.copy(p)(4))


@lru_cache(maxsize=2)
def sq(x):
    print("sq", x)
    return x * x


sq(1), sq(2), sq(1), sq(3), sq(2)
print(sq.cache_info(), sq.cache_parameters(), sq.__name__, sq.__wrapped__(4))
sq.cache_clear()
print(sq.cache_info())


@lru_cache(typed=True)
def ty(x): return type(x).__name__


print(ty(1), ty(1.0), ty(True), ty.cache_info().currsize)


class C:
    def __init__(self): self.n = 0

    @lru_cache
    def m(self, x):
        self.n += 1
        return x, self.n

    @cached_property
    def slow(self):
        "doc of slow"
        self.n += 100
        return self.n

    def base(self, a, b): return a, b
    ten = partialmethod(base, 10)

    @singledispatchmethod
    def show(self, x): return "any"

    @show.register
    def _(self, x: int): return "int"

    @show.register(str)
    def _(self, x): return "str"


c = C()
print(c.m(1), c.m(1), c.m(2), c.slow, c.slow, c.__dict__, C.slow.__doc__, c.ten(5))
print(c.show(1), c.show("a"), c.show(2.0))


@total_ordering
class T:
    def __init__(self, v): self.v = v
    def __eq__(self, o): return self.v == o.v
    def __lt__(self, o): return self.v < o.v if isinstance(o, T) else NotImplemented


print(T(1) <= T(1), T(2) > T(1), T(2) >= T(3), T.__le__.__name__)
try:
    T(1) <= 5
except (TypeError, AttributeError) as e:
    print(type(e).__name__)
print(sorted([3, 1, 2], key=cmp_to_key(lambda a, b: b - a)))


@singledispatch
def g(x): return "obj"


@g.register(int)
@g.register(float)
def _(x): return "num"


@g.register
def _(x: list | tuple): return "seq"


print(g(1), g(2.0), g([]), g(()), g("s"), g.dispatch(bool) is g.registry[int], len(g.registry))


def deco(fn):
    @wraps(fn)
    def w(*a): return fn(*a)
    return w


@deco
def named(x: int) -> str:
    "doc"


print(named.__name__, named.__doc__, named.__wrapped__.__name__, named.__annotations__)
print(functools.WRAPPER_ASSIGNMENTS, functools.WRAPPER_UPDATES)
