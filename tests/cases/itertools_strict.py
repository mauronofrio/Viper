# itertools: when things are read, which arguments are refused, what the iterators look like.
import itertools as I, operator, random
from fractions import Fraction
def show(f, *a, **k):
    try: r = f(*a, **k); print(r if isinstance(r, (int, str, list, tuple, dict)) else repr(r).split(" at 0x")[0])
    except BaseException as e: print(type(e).__name__, e)
class Noisy:
    def __init__(s, n): s.n, s.i = n, 0
    def __iter__(s): return s
    def __next__(s):
        if s.i >= s.n: print("end", end=" "); raise StopIteration
        s.i += 1; print("read", s.i, end=" "); return s.i
class Fails:
    def __init__(s, n): s.n = n
    def __iter__(s): return s
    def __next__(s): s.n -= 1; return s.n if s.n > 0 else 1 // 0
def drain(name, it, n=6):
    out = []
    try:
        for _ in range(n): out.append(next(it))
    except StopIteration: out.append("stop")
    except Exception as e: out.append(repr(e))
    try: again = next(it, "none")
    except Exception as e: again = repr(e)
    print(name, type(it).__name__, iter(it) is it, out, again)
drain("count", I.count()); drain("count", I.count(5, -2)); drain("count", I.count(0.5, 0.25)); drain("count", I.count(2**63 - 2)); drain("count", I.count(Fraction(1, 2), 1)); drain("count", I.count(step=3)); drain("count", I.count(start=1, step=0))
c = I.count(3); next(c); print(c, I.count(1, 2), I.count(1.5), I.count(0, 1.0), I.count(-1, -1)); r = I.repeat("x", 3); print(r); next(r); print(r, I.repeat(5), I.repeat(object=1, times=-4), list(I.repeat(1, times=2)))
drain("repeat", I.repeat(7, 2)); drain("repeat", I.repeat([])); drain("cycle", I.cycle([1, 2])); drain("cycle", I.cycle([])); drain("cycle", I.cycle(Noisy(2)))
drain("acc", I.accumulate([1, 2, 3])); drain("acc", I.accumulate("abc", initial="z")); drain("acc", I.accumulate([3, 4], operator.mul)); drain("acc", I.accumulate([], initial=5)); drain("acc", I.accumulate([])); drain("acc", I.accumulate([1, "a"])); drain("acc", I.accumulate(Noisy(2), func=None, initial=None))
for a in ((3,), (1, 3), (0, None, 2), (2, 9, 3), (None, None), (0,), (5, 2), (1, 8, 3)): print(a, end=" "); drain("islice", I.islice(Noisy(10), *a))
n = Noisy(10); print(list(I.islice(n, 1, 6, 4)), n.i); n = Noisy(3); print(list(I.islice(n, 0, 9, 2)), n.i)
drain("take", I.takewhile(lambda x: x < 3, Noisy(5))); drain("drop", I.dropwhile(lambda x: x < 3, Noisy(5))); drain("ff", I.filterfalse(None, [0, 1, "", 2])); drain("ff", I.filterfalse(lambda x: x % 2, range(5))); drain("ff", I.filterfalse(bool, [0, 1])); drain("comp", I.compress(Noisy(4), [1, 0, 1])); drain("comp", I.compress(data="abc", selectors=[0, 1, 1]))
drain("star", I.starmap(pow, [(2, 3), [3, 2]])); drain("star", I.starmap(lambda *a: a, ["ab", (), {1: 2}])); drain("pair", I.pairwise(Noisy(3))); drain("pair", I.pairwise([1])); drain("batch", I.batched(Noisy(5), 2)); drain("batch", I.batched("abc", n=2, strict=True)); drain("batch", I.batched([], 3))
drain("zl", I.zip_longest(Noisy(1), "abc", fillvalue="-")); drain("zl", I.zip_longest()); drain("zl", I.zip_longest([1], [2])); drain("prod", I.product("ab", [1, 2])); drain("prod", I.product()); drain("prod", I.product([1], [])); drain("prod", I.product("ab", repeat=2)); drain("prod", I.product("ab", repeat=0))
drain("perm", I.permutations([1, 2, 3])); drain("perm", I.permutations("abc", 1)); drain("perm", I.permutations("ab", 3)); drain("perm", I.permutations([], 0)); drain("perm", I.permutations(iterable="ab", r=2)); drain("comb", I.combinations("abcd", 2), 4); drain("comb", I.combinations("ab", 0)); drain("comb", I.combinations("a", 2)); drain("cwr", I.combinations_with_replacement("ab", 2)); drain("cwr", I.combinations_with_replacement("", 1)); drain("cwr", I.combinations_with_replacement("", 0)); drain("fail", I.chain(Fails(2), [1])); drain("fail", I.pairwise(Fails(3))); drain("fail", I.zip_longest(Fails(2), [1]))
# groups are read as they are asked for
g = I.groupby(Noisy(4), lambda x: x // 2); k1, g1 = next(g); print(k1, next(g1)); k2, g2 = next(g); print(k2, list(g1), next(g2), list(g2), type(g2).__name__); print([(k, list(v)) for k, v in g])
print([(k, len(list(v))) for k, v in I.groupby("aabbbc")], [k for k, v in I.groupby([1, 1.0, True, 2])], next(I.groupby(I.count(), lambda x: 5))[0]); a = list(I.groupby("aab")); print([(k, list(v)) for k, v in a]); drain("group", I.groupby([])); print(list(next(I.groupby([3, 3], key=None))[1]))
# tee
a, b = I.tee(Noisy(3)); print(next(a), next(a), next(b)); print(list(a), list(b), type(a).__name__); a, b, c = I.tee("abc", 3); next(a); d, e = I.tee(a); print(list(d), list(e), list(b), list(c)); print(I.tee([], 0), len(I.tee([1], 1)))
a, b = I.tee(range(300000)); print(sum(a)); print(next(b)); del b
for f, args in ((I.count, ("a",)), (I.count, (1, "b")), (I.repeat, ()), (I.repeat, (1, "x")), (I.cycle, (5,)), (I.accumulate, (5,)), (I.islice, ([],)), (I.islice, ([], -1)), (I.islice, ([], 0, -1)), (I.islice, ([], 0, 1, 0)), (I.islice, ([], "a")), (I.islice, ([], 1, 2, 3, 4)), (I.islice, (5, 1)), (I.takewhile, (1, 5)), (I.takewhile, (1,)), (I.dropwhile, (None, 5)), (I.filterfalse, (None, 5)), (I.compress, (5, 5)), (I.starmap, (pow, 5)), (I.pairwise, (5,)), (I.batched, ([], 0)), (I.batched, (5, 1)), (I.zip_longest, (5,)), (I.product, (5,)), (I.permutations, (5,)), (I.permutations, ([], -1)), (I.permutations, ([], "a")), (I.combinations, ([], -1)), (I.combinations, (5, 1)), (I.combinations, ([], "a")), (I.combinations_with_replacement, ([], -1)), (I.groupby, (5,)), (I.tee, (5,)), (I.tee, ([], -1))): show(f, *args)
show(I.product, [1], repeat=-1); show(lambda: list(I.starmap(pow, [5]))); show(lambda: list(I.batched("abc", 2, strict=True))); show(lambda: list(I.takewhile(5, [1]))); show(I.takewhile, pred=1, iterable=2)
print(I.count, I.product, type(I.repeat(1)) is I.repeat, isinstance(I.count(), I.count), I.tee.__name__, [I.islice([], 1), I.groupby([])][0].__class__)
class C(I.count):
    extra = 5
    def __next__(s): return super().__next__() * 2
c = C(4); print(next(c), next(c), c.extra, isinstance(c, I.count), list(zip(C(1), "ab")))
r = random.Random(3)
for _ in range(60):
    p = [r.randrange(4) for _ in range(r.randrange(5))]; k = r.randrange(4)
    print(hash(tuple(I.permutations(p, k))) % 9973, len(list(I.combinations(p, k))), list(I.combinations_with_replacement(p[:2], k))[-2:], sum(1 for _ in I.product(p, repeat=k)), end="; ")
print()
