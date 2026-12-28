# What error messages call the types of the library.
import datetime, decimal, collections, functools, re, io, array, uuid, fractions, random, struct, itertools, hashlib, threading, operator, types, contextvars, socket, sqlite3
for v in (datetime.datetime(1,1,1), datetime.date(1,1,1), datetime.time(), datetime.timedelta(), datetime.timezone.utc, decimal.Decimal(1), decimal.getcontext(), collections.deque(), collections.OrderedDict(), collections.defaultdict(), functools.partial(int), re.compile("a"), re.match("a", "a"), io.BytesIO(), io.StringIO(), array.array("i"), random.Random(), struct.Struct("i"), itertools.count(), itertools.chain(), threading.Lock(), threading.RLock(), operator.itemgetter(1), operator.attrgetter("a"), types.SimpleNamespace(), contextvars.ContextVar("x"), collections.Counter(), fractions.Fraction(1), functools.lru_cache(len), hashlib.md5(), iter([]), {}.keys(), {}.items(), iter({}), types.MappingProxyType({}), sqlite3.connect(":memory:"), operator.methodcaller("a"), datetime.datetime, uuid.UUID(int=1), slice(1), property(), staticmethod(1), object(), NotImplemented, ...,):
    try: v < 5
    except TypeError as e: print(str(e), end=" ")
    try: v ^ 5
    except TypeError as e: print(str(e))
import types
p = types.MappingProxyType({1: 2}); print(type(p).__name__, type(p), repr(p), types.MappingProxyType.__qualname__)
def cells(x):
    def f(): return x, late
    if x: late = "s"
    return f.__closure__
import re
for c in cells(1) + cells(0): print(re.sub("0x[0-9A-Fa-f]+", "0x", repr(c)), type(c))
