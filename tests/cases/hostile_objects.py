# Objects whose special methods change what is being used, or give what they must not.
def show(name, f, *a):
    try:
        r = f(*a)
    except Exception as e:
        r = f"{type(e).__name__}: {e}"
    print(name, "->", r)


def kind(name, f, *a):
    try:
        r = f(*a)
    except Exception as e:
        r = type(e).__name__
    print(name, "->", r)


class K:
    act = None
    def __init__(self, n, same=False): self.n, self.same = n, same
    def __hash__(self): return 1
    def __eq__(self, o):
        if K.act:
            a, K.act = K.act, None
            a()
        return self.same
    def __repr__(self): return f"K{self.n}"


def fill(n, same=False): return {K(i): i for i in range(n)} if not same else {K(0, True): 0}
for same in (False, True):
    for name in ("get", "in", "pop", "set", "eq", "del"):
        d = fill(5) if not same else {K(0, True): "old"}
        K.act = d.clear
        x = K(99)
        f = {"get": lambda: d.get(x), "in": lambda: x in d, "pop": lambda: d.pop(x, None), "set": lambda: d.__setitem__(x, 1), "eq": lambda: d == {K(7): 1, 2: 3}, "del": lambda: d.pop(x, "none")}[name]
        kind(f"dict {name} {same}", f)
        K.act = None
        print(len(d))
for name in ("add", "in", "discard", "and", "sub", "xor", "le", "or"):
    s = {K(i) for i in range(5)}
    o = {K(i) for i in range(20, 25)}
    K.act = lambda: (s.clear(), o.clear(), [s.add(i) for i in range(100)])
    f = {"add": lambda: s.add(K(9)), "in": lambda: K(9) in s, "discard": lambda: s.discard(K(9)), "and": lambda: s & o, "sub": lambda: s - o, "xor": lambda: s ^ o, "le": lambda: s <= o, "or": lambda: s | o}[name]
    try: f()
    except RuntimeError: pass
    K.act = None
    print("set", name, len(s) >= 100)


class R:
    def __init__(self, act): self.act = act
    def __repr__(self): self.act(); return "R"


d = {}
d.update({i: R(d.clear) for i in range(1)}); print(repr(d))
l = []
l.extend([R(l.clear), 1, 2]); print(repr(l))


class I:
    def __init__(self, n, act): self.n, self.act = n, act
    def __index__(self): self.act(); return self.n


for name in ("get", "set", "del", "slice", "setslice", "delslice", "pop", "insert", "mul"):
    l = list(range(50))
    i = I(40, l.clear)
    f = {"get": lambda: l[i], "set": lambda: l.__setitem__(i, 1), "del": lambda: l.__delitem__(i), "slice": lambda: l[i:], "setslice": lambda: l.__setitem__(slice(i, 45), [1, 2]),
         "delslice": lambda: l.__delitem__(slice(i, None, 2)), "pop": lambda: l.pop(i), "insert": lambda: l.insert(i, 5), "mul": lambda: l * i}[name]
    kind("list " + name, f)
    print(l)
for name in ("get", "set", "del", "slice", "pop"):
    b = bytearray(range(50))
    i = I(40, b.clear)
    f = {"get": lambda: b[i], "set": lambda: b.__setitem__(i, 1), "del": lambda: b.__delitem__(i), "slice": lambda: b[i:], "pop": lambda: b.pop(i)}[name]
    kind("bytearray " + name, f)
l = [K(i, True) for i in range(3)]
K.act = l.clear
kind("remove", l.remove, 5)
l = [K(i) for i in range(5)]
K.act = l.clear
kind("index", l.index, 5)

# an exhausted iterator stays so
l = [1]
it = iter(l); print(list(it)); l.append(2); print(list(it), next(it, "end"))
t = iter("ab"); print(list(t), list(t))
r = reversed(l); print(list(r)); l += [1, 2, 3]; print(list(r))


# wrong results of special methods
def of(**k): return type("X", (), {n: (lambda self, *a, v=v: v) for n, v in k.items()})()
kind("bool", lambda: bool(of(__bool__=1))); kind("bool2", lambda: 1 if of(__bool__="") else 2); kind("bool len", lambda: bool(of(__len__=-1))); kind("bool len2", lambda: bool(of(__len__="a")))
kind("len", lambda: len(of(__len__=2.5))); kind("len", lambda: len(of(__len__=True)))
kind("int", lambda: int(of(__int__="a"))); kind("int", lambda: int(of(__int__=2.0))); kind("int", lambda: int(of(__int__=True))); kind("float", lambda: float(of(__float__=1))); kind("float", lambda: float(of(__float__="1")))
kind("index", lambda: [1, 2][of(__index__="a")]); kind("hash", lambda: hash(of(__hash__="a"))); kind("str", lambda: str(of(__str__=1))); kind("repr", lambda: repr(of(__repr__=None)))
kind("bytes", lambda: bytes(of(__bytes__="a"))); kind("format", lambda: format(of(__format__=1))); kind("complex", lambda: complex(of(__complex__=1))); kind("contains", lambda: 1 in of(__contains__=7))
class NoIter:
    __iter__ = None
    __hash__ = None
    __contains__ = None
    __len__ = None
    def __getitem__(self, i): return [1, 2][i]
kind("iter None", lambda: list(NoIter())); kind("hash None", lambda: hash(NoIter())); kind("contains None", lambda: 1 in NoIter()); kind("len None", lambda: len(NoIter()))
kind("object args", lambda: object(1)); kind("no init", lambda: type("N", (), {})(1)); kind("no init kw", lambda: type("N", (), {})(a=1))
kind("list kw", lambda: list(a=1)); kind("int kw", lambda: int(x=1)); kind("tuple", lambda: tuple([1], [2])); kind("dict", lambda: dict([1])); kind("dict2", lambda: dict([(1, 2, 3)]))
kind("append", lambda: [].append()); kind("append", lambda: [].append(1, 2)); kind("sort", lambda: [2, 1].sort(int)); kind("sort kw", lambda: [2, 1].sort(foo=1)); kind("sorted kw", lambda: sorted([2, 1], foo=1)); kind("print kw", lambda: print(foo=1))

# raise and except
def rf(c):
    raise ValueError("v") from c
for c in (1, "a", int, None, KeyError, KeyError("k")):
    try: rf(c)
    except Exception as e: print(type(e).__name__, repr(e.__cause__), e.__suppress_context__)
def nested(t):
    try: raise KeyError
    except t: return "caught"
kind("nested tuple", nested, (ValueError, (KeyError,))); kind("not a class", nested, 5); kind("tuple with int", nested, (5, KeyError)); kind("tuple first", nested, (KeyError, 5))
def swallow():
    try: raise [ValueError, 3][1]
    except TypeError as e: return e
print(swallow())


# generators
def g():
    try:
        yield 1
        yield 2
    except GeneratorExit:
        return "closed"
    except ValueError as e:
        yield f"got {e}"
x = g(); print(next(x), x.close(), x.close())
x = g(); print(x.close()); print(list(x))
x = g(); next(x); print(x.throw(ValueError("a"))); kind("throw 5", x.throw, 5)
x = g(); next(x); print(x.throw(ValueError)); x = g(); next(x); kind("throw int", x.throw, int); x = g(); kind("throw first", x.throw, KeyError("z")); print(list(x))
x = g(); next(x); print(x.throw(ValueError, "three")); kind("send first", g().send, 5)


# __getattribute__, __getattr__
class GA:
    def __init__(self): self.v = 1
    def __getattribute__(self, n): return ("ga", n) if not n.startswith("__") else object.__getattribute__(self, n)
a = GA()
for _ in range(3): print(a.v, a.m)
class Sub(GA): pass
b = Sub(); print([b.v for _ in range(2)])
class Later:
    def __init__(self): self.v = 1
c = Later()
def look(o): return o.v
print(look(c), look(c)); Later.__getattribute__ = lambda self, n: "later"; print(look(c), look(c))
class PG:
    @property
    def p(self): raise AttributeError("inner")
    def __getattr__(self, n): return "fallback " + n
print(PG().p, getattr(PG(), "p", 0), hasattr(PG(), "zz"))
class BA: x = 1
class BB: x = 2
class BC(BA): pass
o = BC(); print(o.x); BC.__bases__ = (BB,); print(o.x, BC.__mro__[1].__name__, isinstance(o, BA), BC in BA.__subclasses__(), BC in BB.__subclasses__())
kind("bases", lambda: setattr(BC, "__bases__", ())); kind("bases", lambda: setattr(BC, "__bases__", 5)); kind("bases cycle", lambda: setattr(BB, "__bases__", (BC,)))
