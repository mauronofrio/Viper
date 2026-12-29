import asyncio
import collections
import collections.abc
import enum
import time
import types
import warnings


def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except BaseException as e: print(type(e).__name__, e)


print(hash(""), hash(b""), hash(memoryview(b"")))


# match: what is a sequence and what is a mapping
def kind(x):
    match x:
        case [*_]: return "seq"
        case {}: return "map"
        case _: return None


class Plain: pass
class Both1(collections.UserDict, collections.abc.Sequence): pass
class Both2(collections.UserList, collections.abc.Mapping): pass
class Both3(dict, collections.abc.Sequence): pass
class Both4(list, collections.abc.Mapping): pass
class Late: 
    def __len__(self): return 0
    def __getitem__(self, i): raise IndexError
class Child(Late): pass
print([kind(x) for x in ([], (), "", b"", bytearray(), range(2), {}, set(), collections.deque(), memoryview(b"ab"), collections.OrderedDict(), collections.UserString("x"), types.MappingProxyType({}), Plain(), Late(), Child())])
for c in Both1, Both2, Both3, Both4:
    try: print(c.__name__, kind(c()))
    except TypeError as e: print(c.__name__, e)
collections.abc.Sequence.register(Late)
print(kind(Late()), kind(Child()))
collections.abc.Mapping.register(Plain)
print(kind(Plain()))


# class patterns and their errors
class P:
    __match_args__ = ("a", "a")
    a = 1
class Q:
    __match_args__ = ["a"]
    a = 1
class R:
    __match_args__ = (5,)
class S5:
    __match_args__ = ("a", "b")
    a, b = 1, 2


def two(x):
    match x:
        case P(1, 1): return "P"
def one_twice(x):
    match x:
        case S5(1, a=1): return "S"
def lst(x):
    match x:
        case Q(1): return "Q"
def num(x):
    match x:
        case R(1): return "R"
def many(x):
    match x:
        case S5(1, 2, 3): return "S"
def none(x):
    match x:
        case Plain(1): return "S"
def notclass(x, c):
    match x:
        case c(): return "c"
def intarg(x):
    match x:
        case int(1, 2): return "c"
show(two, P()); show(one_twice, S5()); show(lst, Q()); show(num, R()); show(many, S5()); show(none, Plain()); show(intarg, 1)
class NS: pass
ns = NS(); ns.c = 5
def dotted(x):
    match x:
        case ns.c(): return "c"
show(dotted, 1)
class K(enum.Enum): A = 0; B = 0; C = 1
def keys(x):
    match x:
        case {K.A: 1, K.B: 2}: return "both"
show(keys, {K.A: 1})
class Seq(collections.abc.Sequence):
    __getitem__ = None
    def __len__(self): return 0
def empty(x):
    match x:
        case []: return "empty"
        case _: return "other"
show(empty, Seq())
class Get:
    def get(self, k, d=None): print("get", k); return d
    def keys(self): return ()
collections.abc.Mapping.register(Get)
def getter(x):
    match x:
        case {"a": 1}: return 1
        case _: return "no"
show(getter, Get())


# bool
show(bool.__new__, 5); show(bool.__new__, bool); show(bool.__new__, bool, 1, 2); show(bool.__new__, int, 1)
show(int.__new__, bool, 0); show(object.__new__, int); show(object.__new__, list); show(dict.__new__, list); show(tuple.__new__, list, ())


# awaiting what cannot be awaited
class NoAwait:
    async def __aenter__(self): return 1
    def __aexit__(self, *a): return 5
class NoEnter:
    def __aenter__(self): return 1
    async def __aexit__(self, *a): return 5
class BadIter:
    def __aiter__(self): return self
    def __anext__(self): return (1,)
class BadIter2:
    def __aiter__(self): return 5
async def w1():
    async with NoAwait(): pass
async def w2():
    async with NoEnter(): pass
async def w3():
    async for x in BadIter(): pass
async def w4():
    async for x in BadIter2(): pass
async def w5():
    async for x in 5: pass
async def w6():
    async with 5: pass
async def w7():
    await 5
class BadAwait:
    def __await__(self): return 5
class CoAwait:
    def __await__(self): return w7()
async def w8(): await BadAwait()
async def w9():
    c = CoAwait()
    await c
class ZeroNext:
    def __aiter__(self): return self
    def __anext__(self): 1 / 0
async def w10():
    async for x in ZeroNext(): pass
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    for f in w1, w2, w3, w4, w5, w6, w7, w8, w9, w10:
        show(asyncio.run, f())
def gen():
    c = w7()
    try: yield from c
    finally: c.close()
show(next, gen())


# time
for a in ((1900, 1, 1, 0, 0, 0, 0, 1, -1), (1900, 0, 1, 0, 0, 0, 0, 1, -1), (1900, 13, 1, 0, 0, 0, 0, 1, -1), (1900, 1, 32, 0, 0, 0, 0, 1, -1), (1900, 1, 1, 24, 0, 0, 0, 1, -1), (1900, 1, 1, 0, 60, 0, 0, 1, -1),
          (1900, 1, 1, 0, 0, 62, 0, 1, -1), (1900, 1, 1, 0, 0, 0, -2, 1, -1), (1900, 1, 1, 0, 0, 0, 0, 367, -1), (1900, 1, 1, 0, 0, 0, 0, 1, 5), (2 ** 40, 1, 1, 0, 0, 0, 0, 1, -1), (-5, 1, 1, 0, 0, 0, 0, 1, -1), (12345, 1, 1, 0, 0, 0, 0, 1, -1), (1, 2), 5, None):
    show(time.asctime, a); show(time.strftime, "%Y", a)
for x in 1e30, -1e30, float("nan"), float("inf"), "x", 2 ** 70:
    show(time.gmtime, x); show(time.localtime, x); show(time.ctime, x)
show(time.mktime, (2 ** 40, 1, 1, 0, 0, 0, 0, 1, -1)); show(time.mktime, (1, 2)); show(time.sleep, -1); show(time.sleep, "x"); show(time.sleep, float("nan"))


@types.coroutine
def old(): return (yield from inner())
async def inner(): return await other()
@types.coroutine
def other():
    x = yield "asks"
    return x
g = old()
print(g.send(None))
try: g.send(7)
except StopIteration as e: print(e.value)
a, b = time.process_time(), time.thread_time()
time.sleep(0.2)
print(time.process_time() - a < 0.1, time.thread_time() - b < 0.1)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    inner()
print([str(x.message) for x in w], [x.category.__name__ for x in w])
