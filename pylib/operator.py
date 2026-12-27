import _viper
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


class itemgetter:
    def __init__(self, item, *items):
        self._items, self._one = (item,) + items, not items

    def __call__(self, o):
        return o[self._items[0]] if self._one else tuple([o[k] for k in self._items])

    def __repr__(self): return f"operator.itemgetter({', '.join(map(repr, self._items))})"


class attrgetter:
    def __init__(self, attr, *attrs):
        self._attrs, self._one = [a.split(".") for a in (attr,) + attrs], not attrs

    def _get(self, o, path):
        for p in path:
            o = getattr(o, p)
        return o

    def __call__(self, o):
        return self._get(o, self._attrs[0]) if self._one else tuple([self._get(o, p) for p in self._attrs])


class methodcaller:
    def __init__(self, name, /, *args, **kw):
        self._name, self._args, self._kw = name, args, kw

    def __call__(self, o):
        return getattr(o, self._name)(*self._args, **self._kw)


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

# These are C functions in CPython: stored on a class they do not become methods.
for _f in (add, sub, mul, truediv, floordiv, mod, pow, neg, pos, lt, le, eq, ne, gt, ge, and_, or_, xor, lshift, rshift, invert, not_, truth, is_, is_not, contains, getitem, concat, setitem, delitem, index, matmul, inv, abs, countOf, length_hint, call, indexOf, iadd, isub, imul, itruediv, ifloordiv, imod, ipow, iand, ior, ixor, ilshift, irshift, imatmul):
    _viper.nobind(_f)
