from itertools import *
import itertools, functools, operator, bisect, heapq, collections
from collections import defaultdict, Counter, deque, OrderedDict, namedtuple, ChainMap
from functools import reduce, lru_cache, partial, wraps, cached_property, total_ordering, cmp_to_key
print(list(chain([1], "ab")), list(product([1, 2], "ab")), list(permutations([1, 2, 3], 2)), list(combinations("abcd", 2)))
print(list(groupby([1, 1, 2, 3, 3]).__iter__())[0][0], [(k, list(g)) for k, g in groupby("aabbc")], list(accumulate([1, 2, 3])), list(zip_longest([1, 2], [3], fillvalue=0)))
print(list(takewhile(lambda x: x < 3, count())), list(islice(cycle("ab"), 5)), list(pairwise([1, 2, 3])), list(starmap(pow, [(2, 3), (3, 2)])), list(product([0, 1], repeat=2)))
print(list(combinations_with_replacement("ab", 2)), list(chain.from_iterable([[1], [2]])), list(compress("abc", [1, 0, 1])), list(islice(range(10), 2, 8, 3)), list(dropwhile(lambda x: x < 2, [1, 2, 1])))
d = defaultdict(list); d["a"].append(1); d["b"]; print(d, dict(d), d["a"])
dd = defaultdict(int)
for ch in "hello": dd[ch] += 1
print(dict(dd), sorted(dd.items()))
c = Counter("mississippi"); print(c, c.most_common(2), c["z"], c + Counter("ms"), c - Counter("miss"), sum(c.values())); c.update("mm"); print(c["m"])
q = deque([1, 2, 3], maxlen=3); q.append(4); q.appendleft(0); print(q, q[0], q[-1], len(q)); q.rotate(1); print(q, q.popleft(), q.pop(), list(q))
P = namedtuple("P", "x y"); p = P(1, y=2); print(p, p.x, p[1], p._replace(x=5), p._asdict(), p == (1, 2)); x, y = p; print(x, y)
try: p.x = 3
except AttributeError as e: print("immutable")
o = OrderedDict([("a", 1), ("b", 2)]); o.move_to_end("a"); print(o, list(o))
print(reduce(lambda a, b: a * b, [1, 2, 3, 4]), reduce(operator.add, [], 5), partial(int, base=2)("101"))
calls = 0
@lru_cache(maxsize=None)
def fib(n):
    global calls; calls += 1
    return n if n < 2 else fib(n - 1) + fib(n - 2)
print(fib(80), calls, fib.cache_info())
class S:
    @cached_property
    def v(self): print("calc"); return 5
s = S(); print(s.v, s.v)
@total_ordering
class T:
    def __init__(s, n): s.n = n
    def __eq__(s, o): return s.n == o.n
    def __lt__(s, o): return s.n < o.n
print(T(1) <= T(1), T(2) > T(1), T(1) >= T(2))
print(sorted([3, 1, 2], key=cmp_to_key(lambda a, b: b - a)), bisect.bisect([1, 3, 5], 3), bisect.bisect_left([1, 3, 5], 3))
h = [5, 1, 4, 2]; heapq.heapify(h); heapq.heappush(h, 0); print([heapq.heappop(h) for _ in range(5)], heapq.nlargest(2, [1, 5, 3]))
print(operator.itemgetter(1)([1, 2]), sorted([{"a": 2}, {"a": 1}], key=operator.itemgetter("a")))
def dec(f):
    @wraps(f)
    def w(*a): return f(*a)
    return w
@dec
def named(): pass
print(named.__name__)
print(ChainMap({"a": 1}, {"a": 2, "b": 3})["b"])
