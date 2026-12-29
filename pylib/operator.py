import _viper

__all__ = ['abs', 'add', 'and_', 'attrgetter', 'call', 'concat', 'contains', 'countOf',
           'delitem', 'eq', 'floordiv', 'ge', 'getitem', 'gt', 'iadd', 'iand',
           'iconcat', 'ifloordiv', 'ilshift', 'imatmul', 'imod', 'imul',
           'index', 'indexOf', 'inv', 'invert', 'ior', 'ipow', 'irshift',
           'is_', 'is_not', 'isub', 'itemgetter', 'itruediv', 'ixor', 'le',
           'length_hint', 'lshift', 'lt', 'matmul', 'methodcaller', 'mod',
           'mul', 'ne', 'neg', 'not_', 'or_', 'pos', 'pow', 'rshift',
           'setitem', 'sub', 'truediv', 'truth', 'xor']

from builtins import abs as _abs
def add(a, b, /): return a + b
def sub(a, b, /): return a - b
def mul(a, b, /): return a * b
def truediv(a, b, /): return a / b
def floordiv(a, b, /): return a // b
def mod(a, b, /): return a % b
def pow(a, b, /): return a ** b
def neg(a, /): return -a
def pos(a, /): return +a
def lt(a, b, /): return a < b
def le(a, b, /): return a <= b
def eq(a, b, /): return a == b
def ne(a, b, /): return a != b
def gt(a, b, /): return a > b
def ge(a, b, /): return a >= b
def and_(a, b, /): return a & b
def or_(a, b, /): return a | b
def xor(a, b, /): return a ^ b
def lshift(a, b, /): return a << b
def rshift(a, b, /): return a >> b
def invert(a, /): return ~a
def not_(a, /): return not a
def truth(a, /): return bool(a)
def is_(a, b, /): return a is b
def is_not(a, b, /): return a is not b
def contains(a, b, /): return b in a
def getitem(a, b, /): return a[b]
def concat(a, b, /):
    if not hasattr(type(a), "__getitem__"):
        raise TypeError(f"'{type(a).__name__}' object can't be concatenated")
    return a + b



def setitem(a, b, c, /):
    a[b] = c


def delitem(a, b, /):
    del a[b]


def index(a, /):
    return _viper.index(a)


class itemgetter:
    def __init__(self, item, /, *items):
        self._items, self._one = (item,) + items, not items

    def __call__(self, o, /):
        return o[self._items[0]] if self._one else tuple([o[k] for k in self._items])

    def __repr__(self): return f"operator.itemgetter({', '.join(map(repr, self._items))})"
    def __reduce__(self): return type(self), self._items


class attrgetter:
    def __init__(self, attr, /, *attrs):
        for a in (attr, *attrs):
            if not isinstance(a, str):
                raise TypeError("attribute name must be a string")
        self._names = (attr, *attrs)
        self._attrs, self._one = [a.split(".") for a in (attr,) + attrs], not attrs

    def _get(self, o, path):
        for p in path:
            o = getattr(o, p)
        return o

    def __call__(self, o, /):
        return self._get(o, self._attrs[0]) if self._one else tuple([self._get(o, p) for p in self._attrs])

    def __repr__(self): return f"operator.attrgetter({', '.join(map(repr, self._names))})"
    def __reduce__(self): return type(self), self._names


class methodcaller:
    def __init__(self, name, /, *args, **kw):
        if not isinstance(name, str):
            raise TypeError("method name must be a string")
        self._name, self._args, self._kw = name, args, kw

    def __call__(self, o, /):
        return getattr(o, self._name)(*self._args, **self._kw)

    def __repr__(self): return f"operator.methodcaller({', '.join([repr(self._name), *map(repr, self._args), *[f'{k}={v!r}' for k, v in self._kw.items()]])})"

    def __reduce__(self):
        if not self._kw:
            return type(self), (self._name, *self._args)
        from functools import partial
        return partial(type(self), self._name, **self._kw), self._args


def matmul(a, b, /): return a @ b
def inv(a, /): return ~a
def abs(a, /): return _abs(a)
def countOf(a, b, /): return sum([1 for x in a if x is b or x == b])

def _c_index(n):
    n = index(n)
    if not -2**63 <= n < 2**63:
        raise OverflowError("Python int too large to convert to C ssize_t")
    return +n


def length_hint(o, default=0, /):
    default = _c_index(default)
    if hasattr(type(o), "__len__"):
        return len(o)
    hint = getattr(type(o), "__length_hint__", None)
    try:
        r = NotImplemented if hint is None else hint(o)
    except TypeError:
        r = NotImplemented
    if r is NotImplemented:
        return default
    if not isinstance(r, int):
        raise TypeError(f"__length_hint__ must be an integer, not {type(r).__name__}")
    if r < 0:
        raise ValueError("__length_hint__() should return >= 0")
    return r


def call(obj, /, *args, **kwargs): return obj(*args, **kwargs)


def indexOf(a, b, /):
    for i, x in enumerate(a):
        if x is b or x == b:
            return i
    raise ValueError("sequence.index(x): x not in sequence")


def iadd(a, b, /): a += b; return a
def isub(a, b, /): a -= b; return a
def imul(a, b, /): a *= b; return a
def itruediv(a, b, /): a /= b; return a
def ifloordiv(a, b, /): a //= b; return a
def imod(a, b, /): a %= b; return a
def ipow(a, b, /): a **= b; return a
def iand(a, b, /): a &= b; return a
def ior(a, b, /): a |= b; return a
def ixor(a, b, /): a ^= b; return a
def ilshift(a, b, /): a <<= b; return a
def irshift(a, b, /): a >>= b; return a
def imatmul(a, b, /): a @= b; return a


def iconcat(a, b, /):
    if not hasattr(type(a), "__getitem__"):
        raise TypeError(f"'{type(a).__name__}' object can't be concatenated")
    a += b
    return a


# These are C functions in CPython: stored on a class they do not become methods.
for _f in (add, sub, mul, truediv, floordiv, mod, pow, neg, pos, lt, le, eq, ne, gt, ge, and_, or_, xor, lshift, rshift, invert, not_, truth, is_, is_not, contains, getitem, concat, setitem, delitem, index, matmul, inv, abs, countOf, length_hint, call, indexOf, iadd, isub, imul, itruediv, ifloordiv, imod, ipow, iand, ior, ixor, ilshift, irshift, imatmul, iconcat):
    _viper.nobind(_f)

for _f in ("add", "sub", "mul", "truediv", "floordiv", "mod", "pow", "neg", "pos", "lt", "le", "eq", "ne", "gt", "ge", "and_", "or_", "xor", "lshift", "rshift", "invert", "not_", "contains", "getitem", "concat", "setitem", "delitem", "index", "matmul", "inv", "abs", "call",
           "iadd", "isub", "imul", "itruediv", "ifloordiv", "imod", "ipow", "iand", "ior", "ixor", "ilshift", "irshift", "imatmul", "iconcat"):
    globals()[f"__{_f.rstrip('_')}__"] = globals()[_f]
