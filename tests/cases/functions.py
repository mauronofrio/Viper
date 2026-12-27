def f(a, b=2, *args, c, d=4, **kw):
    return (a, b, args, c, d, kw)
print(f(1, c=3)); print(f(1, 9, 8, 7, c=3, z=1, y=2))
print(f(*[1, 2, 3], **{"c": 5, "q": 6}))
def g(a, b, /, c, *, d): return a + b + c + d
print(g(1, 2, 3, d=4), g(1, 2, c=3, d=4))
def t(fn, *a, **k):
    try: print(fn(*a, **k))
    except TypeError as e: print("TypeError:", e)
t(g, 1); t(g, 1, 2, 3); t(g, 1, 2, 3, 4, d=1); t(g, 1, 2, 3, d=1, e=3)
t(f); t(f, 1, a=2, c=1)
def h(): pass
t(h, 1); t(h)
def m(x, acc=[]):
    acc.append(x); return acc
print(m(1), m(2), m(3, []))
print((lambda *a, k=1: (a, k))(1, 2, k=3))
print(max([3, 1, 2], key=lambda v: -v), min("b", "a"), max([], default=0))
print(sorted(["bb", "a", "CC"], key=str.lower, reverse=True))
print(f.__name__, (lambda: 0).__name__)
def order():
    def p(x): print(x, end=" "); return x
    r = {p("k"): p("v"), p("k2"): p("v2")}
    [p(1), p(2)][p(0)]
    print(p(3) + p(4) * p(5), p(1) < p(2) < p(0) < p(9))
order()
a, *b, (c, d) = 1, 2, 3, (4, 5); print(a, b, c, d)
*a, b = "xyz"; print(a, b)
a = b = []; a.append(1); print(b, a is b)
i = 0; l = [0, 0, 0]; i, l[i] = 1, 5; print(i, l)
def swap(a, b): return b, a
p, q = swap(1, 2); print(p, q)
try: a, b = 1, 2, 3
except ValueError as e: print(e)
try: a, b, c = [1, 2]
except ValueError as e: print(e)
try: a, b = 5
except TypeError as e: print(e)
