# special methods found through descriptors, as werkzeug's LocalProxy does
import operator
from functools import partial


class Lookup:
    def __init__(self, f=None, fallback=None, class_value=None, is_attr=False):
        self.f, self.fallback, self.class_value, self.is_attr = f, fallback, class_value, is_attr
        if hasattr(f, "__get__"):
            self.bind = lambda i, obj: f.__get__(obj, type(obj))
        elif f is not None:
            self.bind = lambda i, obj: partial(f, obj)
        else:
            self.bind = None

    def __set_name__(self, owner, name): self.name = name

    def __get__(self, instance, owner=None):
        if instance is None:
            return self.class_value if self.class_value is not None else self
        obj = object.__getattribute__(instance, "_t")
        if self.bind is not None:
            return self.bind(instance, obj)
        return getattr(obj, self.name)

    def __call__(self, instance, *a, **k): return self.__get__(instance, type(instance))(*a, **k)


class Proxy:
    __slots__ = ("_t",)
    def __init__(self, t): object.__setattr__(self, "_t", t)
    __doc__ = Lookup(class_value="doc")
    __repr__ = Lookup(repr)
    __str__ = Lookup(str)
    __bytes__ = Lookup(bytes)
    __format__ = Lookup()
    __lt__ = Lookup(operator.lt)
    __eq__ = Lookup(operator.eq)
    __hash__ = Lookup(hash)
    __bool__ = Lookup(bool)
    __getattr__ = Lookup(getattr)
    __setattr__ = Lookup(setattr)
    __delattr__ = Lookup(delattr)
    __dir__ = Lookup(dir)
    __class__ = Lookup(is_attr=True)
    __call__ = Lookup(lambda self, *a, **k: self(*a, **k))
    __len__ = Lookup(len)
    __getitem__ = Lookup(operator.getitem)
    __setitem__ = Lookup(operator.setitem)
    __delitem__ = Lookup(operator.delitem)
    __iter__ = Lookup(iter)
    __next__ = Lookup(next)
    __contains__ = Lookup(operator.contains)
    __add__ = Lookup(operator.add)
    __radd__ = Lookup(lambda a, b: b + a)
    __iadd__ = Lookup(operator.iadd)
    __neg__ = Lookup(operator.neg)
    __int__ = Lookup(int)
    __index__ = Lookup(operator.index)
    __enter__ = Lookup(lambda s: s.__enter__())
    __exit__ = Lookup(lambda s, *a: s.__exit__(*a))


class T:
    x = 1
    def hi(self, n): return f"hi {n} {self.x}"
    def __call__(self, *a, **k): return a, k
    def __enter__(self): print("enter"); return self
    def __exit__(self, *a): print("exit", a[0]); return True


t = T(); p = Proxy(t)
print(p.x, p.hi("a"), hasattr(p, "nope"), getattr(p, "nope", 5)); p.x = 7; print(t.x, p.x); del p.x; print(t.x)
print(p(1, b=2), isinstance(p, T), p.__class__ is T, type(p) is Proxy, "hi" in dir(p), Proxy.__doc__, bool(p), hash(p) == hash(t))
with p as q: print(q is t); 1 / 0
l = Proxy([3, 1, 2]); print(len(l), l[0], l[1:], list(l), 3 in l, l + [9], [0] + l, l == [3, 1, 2], l < [4], str(l), repr(l), f"{l}", sorted(l)); l[0] = 5; del l[1]; print(l); l.append(4); print(l)
l += [8]; print(l, type(l).__name__)
n = Proxy(5); print(n + 1, 1 + n, -n, int(n), [10, 20, 30, 40, 50, 60][n], f"{n:03d}", bool(Proxy(0)), range(n)); print(next(Proxy(iter("ab"))), bytes(Proxy(b"zz")))
