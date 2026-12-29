# types: SimpleNamespace, coroutine, mapping proxies, unions, bad metaclasses; the "n" format under a locale.
import types, copy, pickle, locale, typing, collections.abc
N = types.SimpleNamespace
def t(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except Exception as e: print(type(e).__name__, e)
a, b, c = N(c="cookie"), N(), N(x=1); a.spam = a; b.spam = c; c.spam = b; print(a, b)
class S(N): pass
class F(str): __class__ = N
s = S(ham=8, eggs=9); print(s, S(), copy.replace(s, ham=5), copy.replace(N(x=1), y=2), vars(copy.copy(s)))
t(N, 1, 2); t(N, {"a": 1}, a=2, b=3); t(N, [("z", 1)]); t(N, {1: 2}); t(N, 5); t(hash, N()); t(lambda: N() < N()); t(lambda: N() < 5); t(lambda: N(a=1) <= N(a=1)); t(len, N()); t(lambda: N()["a"])
print(N() == F(), N() != F(), N(a=1) == S(a=1), N(a=1) != N(a=2), N() == {}, N.__module__, N.__name__, N(x=1).__reduce__(), pickle.loads(pickle.dumps(N(q=[1]))))
n = N(**{"a b": 1, "": 2}); print(n); n.__dict__[5] = 1; print(n); t(copy.replace, N(), 1)
class M(type):
    @classmethod
    def __prepare__(*a): return None
class M2(type):
    def __prepare__(*a): return 5
class Q:
    def __prepare__(*a): return None
def mk(m, *b):
    class X(*b, metaclass=m): pass
    return X
for m in M, M2, Q(): t(mk, m)
P = types.MappingProxyType; t(lambda: P[int, str]); p = P({"a": 1}); t(lambda: p | {"b": 2}); t(lambda: {"b": 2} | p); t(P, [1]); t(P, 5); t(lambda: p.copy()); t(lambda: list(reversed(P({1: 2, 3: 4})))); t(P)
print(hash(int | str) == hash(str | int) == hash(typing.Union[int, str]), hash(int | None) == hash(typing.Optional[int]), (int | str) == typing.Union[str, int], hash(p) if False else "")
t(hash, p); print(hash(P((lambda: type("H", (dict,), {"__hash__": lambda s: 7})())())))

class Duck(collections.abc.Generator):
    gi_code, gi_frame, gi_running, gi_yieldfrom = 1, 2, 3, 4
    def send(self, v): return ("send", v)
    def throw(self, *a): return ("throw", len(a))
    def close(self): return "close"
@types.coroutine
def duck(): return Duck()
w = duck(); print(type(w).__name__, w.send(3), w.throw(KeyError), w.close(), w.gi_code, w.cr_frame, w.cr_running, w.cr_await, next(w), iter(w) is w, w.__await__() is w, w.__name__)
def gen():
    r = yield 1
    return r
@types.coroutine
def plain(): return gen()
w = plain(); print(type(w).__name__, w.__name__, w.__qualname__, isinstance(w, collections.abc.Awaitable), isinstance(w, collections.abc.Coroutine))
async def user(): return await plain()
u = user(); print(u.send(None))
try: u.send("r")
except StopIteration as e: print(e.value)
@types.coroutine
def other(): return 5
print(other(), other.__wrapped__.__name__, other.__name__)
@types.coroutine
def native(): return user()
x = native(); print(type(x).__name__); x.close()
async def bad(): await gen()
t(bad().send, None); t(types.coroutine, 5)

ok = False
for name in "de_DE.UTF-8", "German_Germany.1252":
    try: locale.setlocale(locale.LC_NUMERIC, name); ok = True; break
    except locale.Error: pass
if ok:
    for v, f in ((1234567.891, "n"), (123456789012345678901234567890, "n"), (0.123456789, "n"), (1234567, "20n"), (1234567, "020n"), (-1234567, "+n"), (1234567, "d"), (1234567.5, ".10n"), (1e30, "n"), (True, "n"), (12345.5, "015n"), (1234 + 5678.5j, "n"), (float("inf"), "n")): print(repr(format(v, f)))
    print("%d %.2f" % (1234567, 1.5), locale.format_string("%d %.2f", (1234567, 1.5), grouping=True), locale.str(1.5), f"{1234567:n}", str(1.5))
    locale.setlocale(locale.LC_NUMERIC, "C")
print(f"{1234567:n}")
