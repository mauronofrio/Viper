# Code given to exec: assignments with yield, match, with, exceptions.
SRC = '''
def g():
    x = 10
    x += yield "a"
    d = {"k": 1}
    d["k"] += yield x
    l = [(yield d["k"]), (yield "b")]
    return l
def run(gen, *send):
    out = [next(gen)]
    try:
        for s in send: out.append(gen.send(s))
    except StopIteration as e: out.append(("end", e.value))
    return out
print(run(g(), 5, 2, "p", "q"), run((lambda a, *b: [(yield a), (yield b), a])(1, 2), 3, 4), list((lambda: (yield))()))
def m(v):
    match v:
        case [a, 5]: return "first", a
        case [a, b] if b > 9: return "guard", a, b
        case int(n): return "int", n
        case str() as s: return "str", s
        case {"k": k, **rest}: return "map", k, rest
        case [x, *y]: return "star", x, y
        case float(f) | bytes(f): return "or", f
        case None | True: return "const"
    return "none"
class I(int): pass
class P:
    __match_args__ = ("x", "y")
    def __init__(s, x, y): s.x, s.y = x, y
for v in ([1, 5], [1, 10], [1, 2], 7, I(8), True, "s", {"k": 1, "z": 2}, [], (3,), 2.5, None, {1}, b"x"): print(v, m(v))
def left(v):
    match v:
        case [a, b, 5]: pass
        case _: pass
    try: return a, b
    except UnboundLocalError as e: return str(e)
print(left([1, 2, 3])); print(left([1, 2, 5]))
def pos(v):
    match v:
        case P(1, y=q): return "P1", q
        case P(x, y): return "P", x, y
        case I(n): return "I", n
print(pos(P(1, 2)), pos(P(3, 4)), pos(I(5)), pos(6))
def toomany(v):
    match v:
        case P(a, b, c): return 1
try: print(toomany(P(1, 2)))
except TypeError as e: print(e)
class CM:
    def __init__(s, eat): s.eat = eat
    def __enter__(s): return s
    def __exit__(s, t, v, tb): print("exit", t and t.__name__, v, type(tb).__name__, tb is not None and tb.tb_lineno > 0); return s.eat
with CM(True): 1 / 0
with CM(False) as c: print(c.eat)
try:
    with CM(False), CM(False): raise KeyError("x")
except KeyError as e: print("out", e, type(e.__traceback__).__name__)
def fin():
    for i in range(3):
        try:
            if i == 1: continue
            if i == 2: return "ret", i
        finally: print("fin", i)
print(fin())
try:
    try: raise ValueError("a")
    except ValueError as e: raise KeyError("b") from e
except KeyError as e: print(repr(e.__cause__), repr(e.__context__), e.__suppress_context__)
try: e
except NameError as x: print(x)
def deco(*a, **k): return lambda f: (a, k, f.__name__)
@deco(1, z=2)
def named(): pass
print(named, [y := 5, y * 2], (lambda *a, k=3, **kw: (a, k, kw))(1, q=2))
def scope():
    n = 0
    def inc(): nonlocal n; n += 1; return n
    inc(); global gg; gg = inc(); return n
print(scope(), gg, *[i for i in range(3) if i], sep="|")
class Meta(type):
    def __new__(c, n, b, d, **k): return super().__new__(c, n, b, dict(d, extra=k))
class Z(metaclass=Meta, opt=1): a: int = 5; b: "str"
print(Z.extra, Z.a, Z.__annotations__, Z.__qualname__, scope.__name__)
async def co(): return 5
import asyncio
print(asyncio.run(co()), f"{3.14159:.{2}f}{'x'!r:>5}", 1 < 2 < 3, not 1 in [2], [*range(2), *"ab"], {**{"a": 1}, "b": 2})
del gg
try: gg
except NameError as e: print(e)
assert True, "no"
try: assert 0, "yes"
except AssertionError as e: print(e)
'''
ns = {}; exec(SRC, ns); print(sorted(k for k in ns if k[0] != "_")[:8])
def show(s, f=exec):
    try: print(f(s, {}))
    except BaseException as e: print(type(e).__name__, e)
for s in ("for i in 1:\n  def f(): break", "while 0:\n  pass\nelse: continue", "while 0:\n  if 1:\n    try: break\n    finally: pass", "match 5:\n  case _: pass\n  case 1: pass", "from a import", "print 5 6", "exec x", "print -1 if 0 else 0", "return 1", "yield 1", "x = ", "break", "def f(a, a): pass", "nonlocal x", "1 = 2", "f() += 1", "a, b += 1", "import", "class", "(", "'abc", "x = 5\n  y = 6", "if 1:\npass", "del 5", "lambda: (yield)", "print 5", "def f():\n  x = 1\n  global x", "*a", "a = *b", "f(**k, *a)", "f(a=1, 2)", "{1: 2, 3}", "match 5:\n  case x: pass\n  case y: pass", "try: pass", "async def f(): await", "0777", "1__0", "\"\\N{nope}\""): show(s)
