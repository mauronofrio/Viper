"""What a function raises straight into the try that called it: handlers, context and traceback."""
import sys, traceback, threading, asyncio, contextlib


class E1(Exception): pass
class E2(E1): pass


def bad(x, kind=E2):
    if x > 1:
        raise kind("bad", x)
    return x


def where(e):
    out = []
    tb = e.__traceback__
    while tb:
        out.append((tb.tb_frame.f_code.co_name, tb.tb_lineno))
        tb = tb.tb_next
    return out


def plain(x):
    try:
        y = bad(x)
    except E1 as e:
        return repr(e), where(e), repr(e.__context__)
    return y


def wrong(x):
    try:
        bad(x)
    except KeyError:
        return "no"


def with_else(x):
    try:
        r = bad(x)
    except (E1, KeyError):
        r = "caught"
    else:
        r = "else", r
    finally:
        print("finally")
    return r


def in_finally(x):
    try:
        raise E1("in", x)
    finally:
        print("left")


def in_with(x):
    with contextlib.nullcontext():
        raise E1("with", x)


def chained(x):
    try:
        {}[x]
    except KeyError:
        raise E1("chained", x)


def caused(x):
    raise E1("caused") from ValueError(x)


def class_only(x): raise E1
def not_exc(x): raise 3
def deeper(x): return bad(x)
def again(x):
    try:
        bad(x)
    except E1:
        raise
def gen(x):
    raise E1("gen", x)
    yield
def loop(x):
    for i in range(5):
        for j in "ab":
            if i == x: raise E1(i, j)


for f in (in_finally, in_with, chained, caused, class_only, not_exc, deeper, again, gen, loop):
    try:
        r = f(3)
    except Exception as e:
        print(f.__name__, repr(e), where(e), repr(e.__context__), repr(e.__cause__), e.__suppress_context__)
    else:
        print(f.__name__, type(r).__name__)

print(plain(1)); print(plain(2)); print(with_else(1), with_else(2))
try:
    wrong(5)
except E1 as e:
    print("outer", repr(e), where(e))


class C:
    def __init__(self, x=0):
        if x: raise E1("init", x)
        self.shadow = bad
    def m(self, x):
        raise E1("m", x)
    @property
    def p(self): raise E1("p")
    @classmethod
    def c(cls, x): raise E1("c", x)
    @staticmethod
    def s(x): raise E1("s", x)
    def __call__(self, x): raise E1("call", x)
    def __getattr__(self, name):
        if name == "dyn": return bad
        raise AttributeError(name)


class S(C):
    def m(self, x):
        try:
            super().m(x)
        except E1 as e:
            print("super", where(e))
        raise E2("S.m", x)


c, s = C(), S()
def attempt(f):
    try:
        r = f()
    except E1 as e:
        return repr(e), where(e)
    return "ok", r
def m1():
    try: c.m(1)
    except E1 as e: return repr(e), where(e)
def m2():
    try: s.m(1)
    except E1 as e: return repr(e), where(e)
def m3():
    try: c.shadow(5)
    except E1 as e: return repr(e), where(e)
def m4():
    try: C(4)
    except E1 as e: return repr(e), where(e)
def m5():
    try: c.c(4)
    except E1 as e: return repr(e), where(e)
def m6():
    try: c.s(4)
    except E1 as e: return repr(e), where(e)
def m7():
    try: c(4)
    except E1 as e: return repr(e), where(e)
def m8():
    try: c.dyn(4)
    except E1 as e: return repr(e), where(e)
def m9():
    try: c.none(4)
    except AttributeError as e: return repr(e), where(e)
def m10():
    try: bad(c.p)
    except E1 as e: return repr(e), where(e)
def m11():
    try: bad()
    except TypeError as e: return repr(e), len(where(e))
def m12():
    try: bad(bad(1), KeyError)
    except E1 as e: return repr(e), where(e)
def m13():
    try: return bad(7, KeyError)
    except LookupError as e: return repr(e), where(e)
for f in (m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13): print(f.__name__, f(), attempt(f)[0])


def text():
    try: bad(9)
    except E1: return traceback.format_exc()
print([x.split('"')[-1] for x in text().splitlines() if x.startswith(("  File", "Trace", "__main__"))])


def fact(n):
    if n == 0: raise E1("bottom")
    try: return fact(n - 1)
    except E1 as e:
        raise E2("level", n) from None
def many():
    n = 0
    for i in range(3000):
        try: bad2(i)
        except E1: n += 1
    return n
def bad2(i):
    if i % 3: raise E1(i)
print(attempt(lambda: fact(4))[0], many(), sys.exc_info())


def no_loop():
    try: asyncio.get_running_loop()
    except RuntimeError as e: return repr(e)
async def with_loop():
    try: l = asyncio.get_running_loop()
    except RuntimeError as e: return "no"
    return type(l).__name__ != ""
print(no_loop(), asyncio.run(with_loop()), no_loop())


class Count:
    def __init__(self, n, end): self.n, self.end = n, end
    def __iter__(self): return self
    def __next__(self):
        if self.n == 0: raise self.end
        self.n -= 1
        return self.n
class Three:
    def __getitem__(self, i): return (1, 2, 3)[i]
class Keyed:
    def __getitem__(self, i):
        if i == 2: raise KeyError(i)
        return i
class Listed:
    def __getitem__(self, i): return [7, 8][i]
print(list(Count(3, StopIteration)), list(Count(2, StopIteration(5))), max(Count(4, StopIteration)))
a, b, d = Three(); print(a, b, d, list(Three()), 3 in Three(), list(Listed()))
for f in (lambda: list(Count(2, E1("end"))), lambda: [x for x in Keyed()], lambda: next(Count(0, StopIteration("v")))):
    try: f()
    except Exception as e: print(repr(e), [n for n, _ in where(e)])


def g():
    x = yield 1
    return "value"
def nexts(it):
    out = []
    while 1:
        try: out.append(next(it))
        except StopIteration as e: return out, e.value, where(e)
def next1(it):
    try: next(it)
    except StopIteration as e: return repr(e), e.value, len(where(e))
    except TypeError as e: return repr(e)
    return "more"
i = g(); print(next1(i), next1(i), next1(i), next1(iter([])), next1([]), next1(Count(0, StopIteration(3))), next1(iter([4])))
def item(c, k):
    try: return c[k]
    except LookupError as e: return repr(e), where(e)
print(item([1], 5), item((1,), -2), item([1], -1), item("ab", 9), item({}, 1), item([1], True), item(range(3), 7))
def number(x):
    try: n = int(x)
    except (TypeError, ValueError) as e: return repr(e), where(e)
    return n
print(number(None), number("12"), number("x"), number([]), number(3.7))


def worker(out):
    n = 0
    for i in range(20000):
        try: bad2(i)
        except E1 as e: n += e.args[0] == i
    out.append(n)
res = []
ts = [threading.Thread(target=worker, args=(res,)) for _ in range(4)]
for t in ts: t.start()
for t in ts: t.join()
print(res)


def last(it):
    for x in it: pass
    return x
print(last(Three()), last(Listed()), last(Count(3, StopIteration)))
