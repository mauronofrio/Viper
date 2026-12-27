def add(a, b): return a + b
def sub(a, b): return a - b
def mul(a, b): return a * b
def truediv(a, b): return a / b
def floordiv(a, b): return a // b
def mod(a, b): return a % b
def pow(a, b): return a ** b
def neg(a): return -a
def pos(a): return +a
def lt(a, b): return a < b
def le(a, b): return a <= b
def eq(a, b): return a == b
def ne(a, b): return a != b
def gt(a, b): return a > b
def ge(a, b): return a >= b
def and_(a, b): return a & b
def or_(a, b): return a | b
def xor(a, b): return a ^ b
def lshift(a, b): return a << b
def rshift(a, b): return a >> b
def invert(a): return ~a
def not_(a): return not a
def truth(a): return bool(a)
def is_(a, b): return a is b
def is_not(a, b): return a is not b
def contains(a, b): return b in a
def getitem(a, b): return a[b]
def concat(a, b): return a + b


def setitem(a, b, c):
    a[b] = c


def delitem(a, b):
    del a[b]


def index(a):
    return a.__index__()


def itemgetter(*items):
    if len(items) == 1:
        k = items[0]
        return lambda o: o[k]
    return lambda o: tuple([o[k] for k in items])


def _resolve(o, name):
    for p in name.split("."):
        o = getattr(o, p)
    return o


def attrgetter(*names):
    if len(names) == 1:
        n = names[0]
        return lambda o: _resolve(o, n)
    return lambda o: tuple([_resolve(o, n) for n in names])


def methodcaller(name, *args, **kw):
    return lambda o: getattr(o, name)(*args, **kw)


def matmul(a, b): return a @ b
def inv(a): return ~a
def abs(a): return a if a >= 0 else -a if isinstance(a, (int, float)) else a.__abs__()
def countOf(a, b): return sum([1 for x in a if x is b or x == b])
def length_hint(o, default=0): return len(o) if hasattr(o, "__len__") else default
def call(obj, /, *args, **kwargs): return obj(*args, **kwargs)


def indexOf(a, b):
    for i, x in enumerate(a):
        if x is b or x == b:
            return i
    raise ValueError("sequence.index(x): x not in sequence")


def iadd(a, b): a += b; return a
def isub(a, b): a -= b; return a
def imul(a, b): a *= b; return a
def itruediv(a, b): a /= b; return a
def ifloordiv(a, b): a //= b; return a
def imod(a, b): a %= b; return a
def ipow(a, b): a **= b; return a
def iand(a, b): a &= b; return a
def ior(a, b): a |= b; return a
def ixor(a, b): a ^= b; return a
def ilshift(a, b): a <<= b; return a
def irshift(a, b): a >>= b; return a
def imatmul(a, b): a @= b; return a


iconcat = iadd
