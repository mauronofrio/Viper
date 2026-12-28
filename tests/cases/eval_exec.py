import ast

print(eval("1 + 2 * 3"), eval("x ** 2", {"x": 5}), eval("a + b", {"a": 1}, {"b": 2}))
top = 10
print(eval("top + 1"), eval("[i * top for i in range(3) if i != 1]"), eval("{k: v for k, v in zip('ab', (1, 2))}"), eval("sorted({3, 1, 2})"))


def local(a, b=2):
    c = 3
    return eval("a + b + c"), eval("max(a, c)"), sorted(eval("locals()"))


print(local(1))
exec("made = top * 2\ndef twice(x, *, k=1):\n    'Doc.'\n    return x * 2 + k")
print(made, twice(4), twice(4, k=0), twice.__name__, twice.__doc__, twice.__kwdefaults__)

ns = {}
exec('''
import math, os.path as p
from collections import OrderedDict as OD, deque
class Base:
    kind = "base"
    def __init__(self, v): self.v = v
    def show(self): return f"{type(self).__name__}({self.v!r:>5}) {self.kind}"
    @property
    def double(self): return self.v * 2
    @classmethod
    def make(cls, *a, **k): return cls(sum(a) + sum(k.values()))
    __secret = 5
    def secret(self): return self.__secret

class Child(Base, metaclass=type):
    """A child."""
    kind = Base.kind + "+"
    def __init__(self, v):
        super().__init__(v + 1)
        self.w = [v for v in range(v)]
    def __eq__(self, o): return isinstance(o, Child) and __class__ is Child

def fib(n): return n if n < 2 else fib(n - 1) + fib(n - 2)

def counter():
    n = 0
    def inc(by=1):
        nonlocal n
        n += by
        return n
    return inc

def gen(n):
    got = []
    for i in range(n):
        x = yield i
        got.append(x)
    try:
        yield from "ab"
    finally:
        got.append("end")
    return got

def flow(xs):
    out = []
    for x in xs:
        if x == 1: continue
        elif x == 9: break
        try:
            out.append(10 // x)
        except ZeroDivisionError as e:
            out.append(str(e))
        else:
            out.append("ok")
        finally:
            out.append("f")
    else:
        out.append("done")
    n = 3
    while n:
        n -= 1
        if n == 1: break
    a, *b, (c, d) = 1, 2, 3, (4, 5)
    out += [a, b, c, d, n]
    del a
    try: a
    except UnboundLocalError as e: out.append(str(e))
    with open_it() as h: out.append(h)
    return out

class open_it:
    def __enter__(self): return "in"
    def __exit__(self, *a): return False

def shape(x):
    match x:
        case 0 | 1: return "small"
        case [a, *rest] if rest: return a, rest
        case {"k": v, **kw}: return v, kw
        case str() as s: return s.upper()
        case Child(v=n): return n
        case None: return "none"
    return "?"

total = 0
for i in range(4): total += i
fs = [lambda y=i: y + total for i in range(3)]
g = (a * b for a in range(3) for b in range(2) if a)
s = [(y := x + 1, y * 2) for x in (1, 2)]
''', ns)
print(ns["Child"](3).show(), ns["Child"](3).w, ns["Child"].make(1, 2, z=3).double, ns["Child"](1).secret(), ns["Child"](1) == ns["Child"](2), ns["Child"].__doc__)
print(ns["fib"](15), ns["math"].pi > 3, ns["p"].basename("a/b"), ns["OD"](a=1), ns["total"], [f() for f in ns["fs"]], list(ns["g"]), ns["s"], ns["y"])
c = ns["counter"]()
print(c(), c(5), c())
g = ns["gen"](2)
print(next(g), g.send("A"), g.send("B"), next(g))
try:
    next(g)
except StopIteration as e:
    print(e.value)
print(ns["flow"]([5, 1, 0, 2]), ns["flow"]([9]))
print([ns["shape"](x) for x in (1, [1, 2, 3], {"k": 1, "z": 2}, "abc", ns["Child"](4), None, 3.5)])
print("__builtins__" in ns, ns["fib"].__code__.co_name, ns["fib"].__globals__ is ns if hasattr(ns["fib"], "__globals__") else "")

for bad in ("1 +", "a b", "f(", "x = 1 = 2", "1x", "'abc", "if 1:\npass", "def f(a, a): pass", "return 1", "f(a=1, 2)", "x = )", "for 1 in x: pass", "(1, 2", "a = b c"):
    try:
        exec(bad)
        print("no error", bad)
    except SyntaxError as e:
        print(type(e).__name__, e.msg, e.lineno)
for bad in ("nope", "1/0", "[][3]", "undefined.x"):
    try:
        eval(bad)
    except Exception as e:
        print(type(e).__name__, e)
try:
    eval("open('x')", {"__builtins__": {}})
except NameError as e:
    print(e)

code = compile("a + 1", "<calc>", "eval")
print(eval(code, {"a": 1}), eval(code, {"a": 2}), code.co_filename, code.co_names)
tree = ast.parse("x = [1, 'two', 3.0]\nprint(x)")
print(ast.dump(tree))
print(ast.literal_eval("{'a': [1, -2.5, None, True], 'b': (1, 2), 'c': {1, 2}, 'd': b'x'}"), ast.literal_eval(" 1+2j"))
for bad in ("a", "f(1)", "1 + 1"):
    try:
        ast.literal_eval(bad)
    except ValueError as e:
        print(type(e).__name__, str(e).split(" on line")[0].split(" at 0x")[0])
print(ast.unparse(ast.parse("def f(a, *b, c=1, **d) -> int:\n  return (a+b)*c if d else [x for x in y]\nclass A(B, m=1): x: int = 5\nf'{x!r:>{w}}'")))


class Double(ast.NodeTransformer):
    def visit_Constant(self, n): return ast.copy_location(ast.Constant(n.value * 2), n)


t = ast.fix_missing_locations(Double().visit(ast.parse("3 + 4", mode="eval")))
print(eval(compile(t, "", "eval")), [type(n).__name__ for n in ast.walk(t)])

more = {"ast": ast}
exec('''
import asyncio, inspect
async def tick(x):
    await asyncio.sleep(0)
    return x
async def agen(n):
    try:
        for i in range(n):
            await asyncio.sleep(0)
            got = yield i
            if got: print("got", got)
    finally:
        await asyncio.sleep(0)
        print("closed")
class CM:
    async def __aenter__(self): return await tick("cm")
    async def __aexit__(self, t, e, tb): print("exit", t and t.__name__); return t is KeyError
async def main():
    print([x async for x in agen(3)], {await tick(i) for i in (1, 2)}, [await tick(1), 2 if await tick(0) else 3, await tick(4) or 5])
    async for x in agen(9):
        if x == 1: break
    async with CM() as c: print(c); raise KeyError(1)
    g = agen(5)
    print(await g.__anext__(), await g.asend("s"))
    await g.aclose()
    print([x async for x in (i * 2 async for i in agen(2))])
    return await asyncio.gather(tick(1), tick(2))
print(asyncio.run(main()), inspect.iscoroutinefunction(tick), inspect.isasyncgenfunction(agen), inspect.signature(agen))

def star(f):
    try: f()
    except* ValueError as e: print("V", e.exceptions)
    except* (TypeError, KeyError) as e: print("TK", e.exceptions)
    else: print("no error")
    finally: print("fin")
def boom(): raise ExceptionGroup("g", [ValueError(1), KeyError(2)])
star(boom); star(lambda: None); star(lambda: int("x"))
def deco(f):
    def w(*a, **k): return "<" + f(*a, **k) + ">"
    return w
@deco
def hi(a: int, /, b: "str" = "b", *c, d, **e) -> str: return f"{a}{b}{c}{d}{e}"
print(hi(1, d=2), hi(1, 2, 3, d=4, z=5))
try: hi()
except TypeError as e: print(e)
def ctx():
    try:
        try: 1 / 0
        except ZeroDivisionError as e: raise ValueError("v") from e
    except ValueError as e: return type(e.__cause__).__name__, type(e.__context__).__name__
print(ctx())
''', more)
f = compile("def f():\n  '''One.\n\n     Two.'''\n  return [locals() for a in (1,)]\nf()", "n.py", "exec")
s = {}
exec(f, s)
print(s["f"].__doc__.split("\n"), len(s["f"]()))
import builtins
print(builtins.eval("1 + 1"), getattr(builtins, "exec").__name__)
