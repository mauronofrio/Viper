"""Generator expressions given straight to any, all, tuple, list, set, sorted and join: what they compute, and what is seen when they fail."""
import sys
import traceback


def shown(f, *a):
    try:
        return f(*a)
    except BaseException as e:
        c = e.__cause__
        return type(e).__name__, str(e), [(x.name, x.lineno) for x in traceback.extract_tb(e.__traceback__)][1:], c and (type(c).__name__, [x.name for x in traceback.extract_tb(c.__traceback__)])


class Truth:
    def __init__(self, v): self.v = v
    def __bool__(self):
        print("bool", self.v)
        return self.v
    def __eq__(self, o): return Truth(self.v == o)
    def __hash__(self): return 1


def plain(xs, k):
    return any(x > k for x in xs), all(x > k for x in xs), tuple(x + k for x in xs), list(x * k for x in xs if x % 2), set(x // 2 for x in xs), sorted(-x for x in xs), \
        sorted((x % 3 for x in xs), reverse=True), sorted((x for x in xs), key=lambda v: -v), ", ".join(str(x) for x in xs), "".join(c for c in "a-b" if c != "-"), b"-".join(bytes([x]) for x in xs)


print(plain([3, 4, 9], 3), plain((), 1), plain(range(70, 74), 71))


def nested(rows):
    return any(c == 5 for r in rows for c in r), tuple((a, b) for a in rows for b in a if b > 1), all(any(c for c in r) for r in rows), tuple(tuple(c + len(r) for c in r) for r in rows), \
        [any(c == x for c in (1, 2)) for x in range(4)], tuple([y for y in r if y] for r in rows)
print(nested([[1, 2], [0, 5], [3]]))


def stops():
    log = []
    def see(x):
        log.append(x)
        return x
    return any(see(x) == 2 for x in range(9)), all(see(x) < 2 for x in range(9)), log, any(see(x) for x in ()), any(True for _ in iter(lambda: 1, 2))
print(stops())


def truths():
    return any(Truth(x) for x in (False, True, True)), all(Truth(x) for x in (True, False, True)), any(Truth(1) == x for x in (0, 1)), all(not Truth(x > 1) for x in (0, 1)), any(Truth(x > 0) and x for x in (1, 0))
print(truths())


def names(k):
    x = "outer"
    funcs = tuple((lambda: x) for x in range(3))
    late = [f() for f in funcs]
    if any((found := y) > k for y in (1, 5, 9)):
        late.append(found)
    adders = list(lambda z, y=y: z + y + k for y in range(2))
    def inner():
        return x, any(x == c for c in ("outer",)), tuple(k + i for i in range(2))
    return x, late, [a(1) for a in adders], inner(), tuple(x for x in [x])
print(names(4))


def generator(xs):
    for x in xs:
        yield any(y == x for y in (1, 2))
        k = tuple(z + x for z in (1, 2))
        yield k
try:
    print(list(generator([1, 7])))
except TypeError as e:
    print(e)


def fails(what):
    if what == "elt":
        return any(1 // x for x in (0, 1))
    if what == "iter":
        return tuple(x for x in 5)
    if what == "inner iter":
        return tuple(y for x in (1, 2) for y in x)
    if what == "stop":
        return tuple(next(iter(())) for x in (1, 2))
    if what == "stop all":
        return all(next(iter(())) for x in (1, 2))
    if what == "unbound":
        r = any(later == x for x in (1, 2))
        later = 1
        return r
    if what == "global":
        return any(nowhere == x for x in (1, 2))
    if what == "join":
        return ", ".join(x for x in ("a", 1))
    if what == "hash":
        return set([x] for x in (1, 2))
    if what == "order":
        return sorted(x for x in (1, "a"))
    if what == "unpack":
        return list(a for a, b in ((1, 2), (3,)))
    if what == "next":
        def bad():
            yield 1
            raise ValueError("in the source")
        return tuple(x for x in bad())
    if what == "two":
        return any((x for x in (1,)), 2)
    if what == "exit":
        return any(sys.exit(3) for x in (1,))
    if what == "try":
        try:
            return all(
                {}[x]
                for x in (1, 2))
        except KeyError as e:
            return "caught", e.args, sys.exc_info()[0].__name__


for w in ("elt", "iter", "inner iter", "stop", "stop all", "unbound", "global", "join", "hash", "order", "unpack", "next", "two", "exit", "try"):
    print(w, shown(fails, w))


def depth():
    f, n = sys._getframe(), 0
    while f:
        f, n = f.f_back, n + 1
    return n
def depths():
    return depth(), tuple(depth() for _ in "a"), [tuple(depth() for _ in "a") for _ in "a"], any(sys._getframe().f_code.co_name == "<genexpr>" for _ in "a")
print(depths())


class C:
    __secret = 4
    xs = tuple(x + 1 for x in (1, 2))
    def m(self, any_=3):
        return any(self.__secret == x for x in (3, 4)), tuple(type(self).__name__ + str(i) for i in range(2)), all(isinstance(v, int) for v in (any_, self.__secret))
print(C.xs, C().m(), tuple(x for x in "module"), any(x == "z" for x in "module"))


def hidden():
    any = lambda g: ("mine", list(g))
    return any(x for x in (1, 2)), (lambda: tuple(x for x in "ab"))()
print(hidden())


async def later(xs):
    return any(x == 2 for x in xs), tuple([x async for x in agen()]), [y async for y in agen() if all(y != z for z in (5, 6))]
async def agen():
    for i in range(2): yield i + 5
import asyncio
print(asyncio.run(later([1, 2])))


def deleting():
    it = [1, 2, 3]
    r = tuple(it.pop() for _ in tuple(it))
    e = 5
    del e
    return r, it, shown(lambda: any(e for _ in "a"))[0:2]
print(deleting())


def stopped():
    return next(next(iter(())) for x in (1, 2))
print(shown(stopped))
