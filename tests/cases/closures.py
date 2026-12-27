def counter():
    n = 0
    def inc(by=1):
        nonlocal n
        n += by
        return n
    return inc
c = counter(); d = counter()
print(c(), c(5), d(), c())
fs = [lambda: i for i in range(3)]
print([f() for f in fs])
fs = [lambda i=i: i for i in range(3)]
print([f() for f in fs])
def outer():
    x = "outer"
    def mid():
        def inner():
            return x
        return inner
    x = "changed"
    return mid()()
print(outer())
def deco(times):
    def wrap(f):
        def g(*a, **k):
            return [f(*a, **k) for _ in range(times)]
        return g
    return wrap
@deco(2)
def hi(name, *, end="!"):
    return "hi " + name + end
print(hi("bob"), hi("al", end="?"))
def fact(n): return 1 if n <= 1 else n * fact(n - 1)
print(fact(30))
def even(n): return True if n == 0 else odd(n - 1)
def odd(n): return False if n == 0 else even(n - 1)
print(even(50))
compose = lambda *fs: (lambda x: compose(*fs[1:])(fs[0](x)) if fs else x)
print(compose(lambda x: x + 1, lambda x: x * 2)(3))
x = 10
def shadow():
    try:
        print(x)
    except UnboundLocalError as e:
        print(type(e).__name__, e)
    x = 5
    return x
print(shadow(), x)
def g():
    global newg
    newg = 7
g(); print(newg)
if (n := len("hello")) > 3: print(n)
print([y := 1, y + 1], y)
print([(lambda: k * j)() for k in range(2) for j in range(3) if j != 1])
