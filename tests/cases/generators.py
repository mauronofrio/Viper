def gen(n):
    try:
        for i in range(n):
            got = yield i
            if got: print("got", got)
        return "done"
    finally: print("closed")
g = gen(3); print(next(g), g.send("x"), next(g))
try: next(g)
except StopIteration as e: print("stop", e.value)
def deleg():
    r = yield from gen(2)
    print("r", r)
    yield from [7, 8]
print(list(deleg()))
g = gen(5); next(g); g.close(); print(list(g))
def catcher():
    while True:
        try: yield 1
        except ValueError as e: print("caught", e); yield 99
c = catcher(); next(c); print(c.throw(ValueError("v"))); print(next(c))
def fib():
    a, b = 0, 1
    while True: yield a; a, b = b, a + b
import itertools
print(list(itertools.islice(fib(), 10)), next(x for x in fib() if x > 1000))
print(sum(x * x for x in range(10)), list(map(lambda a, b: a + b, [1, 2], [3, 4])), list(filter(None, [0, 1, "", 2])))
e = enumerate("ab", 1); print(next(e), list(e)); z = zip([1, 2, 3], "ab"); print(list(z))
class It:
    def __init__(s): s.n = 0
    def __iter__(s): return s
    def __next__(s):
        s.n += 1
        if s.n > 3: raise StopIteration
        return s.n
print(list(It()), [*It()], sum(It()), 2 in It(), dict(zip(It(), "abc")))
def tree(t):
    if t: yield from tree(t[0]); yield t[1]; yield from tree(t[2])
print(list(tree(((None, 1, None), 2, (None, 3, None)))))
print(any(x > 2 for x in [1, 2, 3]), all([]), next(iter([]), "def"), list(reversed([1, 2, 3])))
def ctx():
    x = yield
    while x: x = yield x * 2
k = ctx(); next(k); print(k.send(4), k.send(5))
print({x: y for x, y in zip("ab", range(2))}, {x % 3 for x in range(9)}, [[i * j for j in range(3)] for i in range(3)])
