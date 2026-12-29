# exec(): names in class bodies, global statements in nested scopes, eval and exec through other names.
def run(text, *names, **given):
    g = {"__name__": "m", **given}
    try: exec(text, g)
    except Exception as e: print(type(e).__name__, e)
    print({n: g.get(n) for n in names})


run('''
def test(x):
    class Foo:
        global x
        def __call__(self, y): return x + y
    return Foo()
x = 0
a = test(6)(2)
x = -1
b = test(3)(5)
''', "a", "b", "x")
run('''
x = 42
def f():
    x = 43
    class A:
        exec("x = 44")
        y = x
        def g(self): return x
    return A.y, A().g()
r = f()
''', "r")
run('''
x = 42
class X:
    locals()["x"] = 43
    y = x
class Z:
    y = x
    x = 5
    z = x
    del x
    w = x
r = X.y, Z.y, Z.z, Z.w
''', "r")
run('''
def f():
    y = 1
    def g():
        global y
        return y
    def h(): return y + 1
    return g, h
y = 9
g, h = f()
a, b = g(), h()
''', "a", "b")
run('''
def f():
    global x
    def g():
        def h(): return x
        return h
    x = 7
    return g()()
a = f()
def k():
    x = 1
    def g():
        global x
        x = 2
        def h():
            return x
        return h()
    return x, g()
b = k()
''', "a", "b", "x")
run('''
def f(x):
    class C:
        x = x
    return C
try: f(1)
except NameError as e: r = str(e)
''', "r")
run('''
class A:
    x = 1
    def f(self): return x
    y = [x for _ in range(2)]
''', "r")
run('''
class A:
    x = 1
    y = [i for i in (x, 2)]
    def f(self): return __class__, super().__init__ is not None
r = A.y, A().f()[0] is A
''', "r")
run('''
def outer():
    v = 1
    def inner():
        nonlocal v
        class C:
            nonlocal v
            v = 5
            def m(self):
                nonlocal v
                v += 1
        C().m()
        return hasattr(C, "v")
    return inner(), v
r = outer()
''', "r")
def f(x):
    class C:
        def f(self): return x
        def g(self, y): e = eval; return e("y + 1", {"y": y}), eval("x + 1" if y else "0") if y == 0 else None
    return C
print(f(3)().g(0))
x = 5
code = compile("x + 1", "", "eval"); print(eval(code), eval(code, {"x": 1}), eval(code, {}, {"x": 2}))
for where, text in (("g", "x = 1; global x"), ("p", "def f(x):\n global x"), ("u", "def f():\n print(x)\n global x"), ("a", "def f():\n x: int = 1\n global x"), ("n", "def f():\n nonlocal x"), ("m", "nonlocal x"), ("b", "def f():\n x = 1\n def g():\n  x = 2\n  nonlocal x"), ("c", "def f(x):\n def g(x):\n  nonlocal x"), ("d", "def f():\n x = 0\n def g():\n  global x\n  nonlocal x"),
                    ("e", "def f(a, a): pass"), ("h", "lambda a, a: 1"), ("i", "class C:\n return 1"), ("j", "return"), ("k", "[x := 1 for x in y]"), ("l", "[(x := 1) for x in y]"), ("o", "[i for i in (j := y)]"), ("q", "class C: [(z := 1) for x in y]"), ("r", "yield"), ("s", "[(yield 1) for x in y]"), ("t", "def f(): [(yield 1) for x in y]"), ("v", "def f():\n def bar():\n  [i async for i in els]"),
                    ("w", "async def f():\n def bar():\n  [i for i in els async for b in els]"), ("x", "async def f():\n  [i async for i in els]"), ("y", "def f():\n await x"), ("z", "async def f():\n yield 1\n return 2"), ("aa", "async for x in y: pass"), ("bb", "def f():\n async with x: pass"), ("cc", "async def f(): yield from x"), ("dd", "def f():\n global x\n x: int = 1"), ("ee", "def f(x):\n x: int")):
    try: compile(text, "<t>", "exec"); print(where, "ok")
    except SyntaxError as e: print(where, type(e).__name__, e.msg, (e.lineno, e.offset))
for where, text in (("A", "def f(): return {a: b async for a in x}"), ("B", "def f(): return {a: b for a in x}, (a async for a in x)"), ("C", "async def f(): return {a: await b for a in x}, [[c async for c in a] for a in x]"), ("D", "[i for i in a if (j := i) for j in b]"), ("E", "[i for i in a if (j := i)]"), ("F", "(lambda: (z := 1))"), ("G", "[lambda: (i := 1) for i in x]"), ("H", "[i for i in (lambda: (j := 1))()]"),
                    ("I", "def f():\n global x, x\n global x"), ("J", "class C:\n x = 1\n global x"), ("K", "class C:\n global x\n def f(self): x = 1"), ("L", "def f(x):\n global y\n (y): int\n (y): int = 1"), ("M", "def f():\n for x in y: pass\n global x"), ("N", "def f():\n import x\n global x"), ("O", "def f():\n def x(): pass\n global x"), ("P", "global x\nx: int = 1"), ("Q", "x: int = 1\nglobal x"),
                    ("R", "def f(*a, a): pass"), ("S", "def f(a, *, b, **b): pass"), ("T", "async def f():\n return 1\n yield"), ("U", "async def f():\n return\n yield"), ("V", "async def f():\n def g(): return 1\n yield"), ("W", "{(yield): 1 for x in y}"), ("X", "def f(): ((yield from x) for x in y)"), ("Y", "def f(): (x for x in (yield))"), ("Z", "x + 1:\n"), ("1", "(x, y): int"), ("2", "(x, y):\n"), ("3", "f(): int")):
    try: compile(text, "<t>", "exec"); print(where, "ok")
    except SyntaxError as e: print(where, type(e).__name__, e.msg, (e.lineno, e.offset))
