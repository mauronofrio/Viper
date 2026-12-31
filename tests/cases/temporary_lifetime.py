# A value that an expression only passes through goes away as soon as it has been used, not at the end of the statement.
class T:
    def __init__(self, n, inner=None): self.n = n; self.inner = inner; self.items = [n]
    def __del__(self): print("del", self.n)
    def meth(self): print("meth", self.n); return self.n
    def get(self): return self.inner
    def __getitem__(self, i): return self.inner
    def __add__(self, o): return T(self.n + "+" + o.n)
    def __iter__(self): return iter([self.n])


def show(*a): print("show", *a); return a


def make(n): return T(n, T(n + "-in"))


show(make("a").n)
print("--")
make("b").inner.meth()
print("--")
make("c").get().meth()
print("--")
make("d")[0].meth()
print("--")
show(make("e").items[0], show("later"))
print("--")
(T("f") + T("g")).meth()
print("--")
x = make("h").inner.n + str(show("then"))
print("--")
x = [y for y in make("i").inner]
print("--")
if make("j").inner.n:
    print("in if")
print("--")
len(make("k").items) + len(show(1))
print("--")
make("l").inner.n.upper().join(show("m"))
print("--")
not make("n").n == show("o")
print("--")
make("p").inner.items.append(show("q"))
print("--")
make("r").inner.x = show("s")
print("--")
make("t").items[show(0)[0]] = show("u")
print("--")


def f():
    return make("v").inner.n, show("w")


f()
print("--")
f"{make('x').n}{show('y')}"
print("--")
make("z").n < "zz" < show("k")[0]
