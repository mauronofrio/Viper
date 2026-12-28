import sys, threading, json, functools
class Res:
    log = []
    def __init__(self, n): self.n = n
    def __enter__(self): return self
    def __exit__(self, t, v, tb): Res.log.append((self.n, t and t.__name__)); return False
def down(k, *extra, **kw):
    r = Res(k)
    with r:
        try:
            if k == 0: raise KeyError("bottom", *extra)
            return [down(k - 1, *extra, **kw) for _ in range(1)][0]
        finally: Res.log.append(("fin", k))
try: down(4, 1, a=2)
except KeyError as e: print(e.args)
print(Res.log); Res.log.clear()
def many(n, a=1.5, b=2.5):                     # floats kept in registers across a throw
    s = 0.0
    for i in range(n):
        x = a * i; y = b + i; z = x - y
        try:
            if i % 3 == 0: raise ValueError(i)
            if i % 3 == 1: int("x")
            s += x
        except ValueError as e: s += z + y * 0.5
        else: s -= y
        finally: s += 0.25
    return s
print(many(3000))
def through_c(n):                              # across sort, map, comparison, repr, key functions
    class Bad:
        def __init__(s, v): s.v = v
        def __lt__(s, o): raise TypeError("lt")
        def __repr__(s): raise RuntimeError("repr")
        def __eq__(s, o): raise LookupError("eq")
        def __hash__(s): return 1
    out = []
    for f in (lambda: sorted([Bad(1), Bad(2)]), lambda: [Bad(1)] == [Bad(2)], lambda: str([Bad(1)]), lambda: list(map(int, ["1", "z"])),
              lambda: {Bad(1): 1, Bad(2): 2}, lambda: sorted([3, 1], key=lambda x: 1 // 0), lambda: json.loads("{bad"), lambda: max([]), lambda: functools.reduce(lambda a, b: a.x, [1, 2])):
        for _ in range(n):
            try: f()
            except Exception as e: last = f"{type(e).__name__}: {e}"
        out.append(last)
    return out
print(through_c(50))
def nested():
    try:
        try: raise ValueError("a")
        except ValueError as e:
            try: raise KeyError("b") from e
            finally: 
                try: raise OSError("c")
                except OSError as x: print(repr(x), repr(x.__context__))
    except KeyError as e: print(repr(e), repr(e.__cause__), repr(e.__context__))
nested()
def gen():
    try:
        while True:
            try: yield 1
            except ValueError as e: print("gen", e); yield 2
    finally: print("gen fin")
g = gen(); next(g); print(g.throw(ValueError("v"))); g.close()
def rec(n): return rec(n + 1) + 1
for _ in range(3):
    try: rec(0)
    except RecursionError as e: print(type(e).__name__)
def worker(k, out):
    c = 0
    for i in range(500):
        try: down(3) if i % 50 == 0 else {}[i]
        except KeyError: c += 1
    out.append(c)
out = []; ts = [threading.Thread(target=worker, args=(i, out)) for i in range(6)]; [t.start() for t in ts]; [t.join() for t in ts]; print(out)
def ret():
    for i in range(3):
        try: raise ValueError
        except ValueError: continue
        finally:
            if i == 2: return "from finally"
print(ret())
sys.exit(3)
