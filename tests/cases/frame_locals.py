import sys, inspect
def show(d): return {k: v for k, v in sorted(d.items())}
def who():
    f = sys._getframe(1); return show(f.f_locals)
def a(x, *y, k=3, **z):
    w = x * 2
    r = who()
    late = 1
    return r
print(a(1, 2, q=5))
def outer(v):
    n = v + 1
    def inner(p):
        nonlocal n
        n += p
        return who()
    return inner(10)
print({k: v for k, v in outer(1).items()})
def two():
    here = "two"
    def up(): return sys._getframe(2).f_locals["here"]
    def mid(): return up()
    return mid()
print(two())
def back():
    secret = 7
    return look()
def look(): return inspect.currentframe().f_back.f_locals["secret"]
print(back())
def interp(s): return s.format(**sys._getframe(1).f_locals)
def hello(name): age = 3; return interp("{name} is {age}")
print(hello("Bo"))
def bad(q):
    m = [q]
    del q
    return m[5]
def mid(z):
    t = "t"
    try: bad(z)
    finally: t = "u"
try: mid(4)
except IndexError as e:
    tb = e.__traceback__
    while tb: print(tb.tb_frame.f_code.co_name, show(tb.tb_frame.f_locals) if tb.tb_frame.f_code.co_name != "<module>" else ""); tb = tb.tb_next
def g(p, *b, k=1, **c):
    x = p + 1
    yield x
    y = x
    yield who()
i = g(1, 2, z=4); G = inspect.getgeneratorlocals
print(show(G(i))); print(next(i), show(G(i))); print(next(i)); print(show(i.gi_frame.f_locals)); print(list(i), G(i), i.gi_frame)
def cellgen(p):
    def f(): return p
    q = 1
    yield f()
i = cellgen(8); print(show(G(i))); next(i); print(sorted(G(i)))
async def co(p):
    q = 2
    return p
c = co(5); print(inspect.getcoroutinelocals(c)); c.close(); print(inspect.getcoroutinelocals(c))
async def ag(p): yield p
print(inspect.getasyncgenlocals(ag(7)))
for f in (G, inspect.getcoroutinelocals, inspect.getasyncgenlocals):
    try: print(f(3))
    except TypeError as e: print(e)
class K:
    def m(self, v): return sorted(who())
print(K().m(1), (lambda u: who())(9))
def ge():
    k = 5
    yield from map(eval, ["k + 1"])
print(list(ge()))
def dead():
    t = 1; return sys._getframe()
fr = dead(); print(show(fr.f_locals), fr.f_code.co_name)
print(inspect.getargvalues(sys._getframe()).args)
def av(a, b=2, *c, **d): return inspect.getargvalues(sys._getframe())
r = av(1, 3, 4, e=5); print(r, inspect.formatargvalues(*r))
