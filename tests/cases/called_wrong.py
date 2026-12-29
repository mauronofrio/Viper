# Special methods with too few arguments raise TypeError, and the names that built-in types define can be used.
import types


def tell(f, *a):
    try:
        print(f(*a))
    except TypeError:
        print("TypeError")
    except Exception as e:
        print(type(e).__name__, e)


def g(): pass


class P:
    @property
    def x(self): "doc"


class Deep(int): pass


u = int | str
for f in (object().__new__, ValueError(1).__setstate__, OSError(1, "a").__setstate__, u.__getitem__, list[int].__getitem__, list[int].__eq__, u.__eq__, types.SimpleNamespace().__eq__):
    tell(f)
tell(ValueError(1).__setstate__, 1)
print(b"ab".__bytes__(), range(0).__bool__(), range(2).__bool__(), [].__class_getitem__(int), dict.__class_getitem__((int, str)))
print(int.__base__, bool.__base__, object.__base__, P.__base__, Deep.__base__, ValueError.__base__, OSError.__base__)
print(type.__or__(int, str), type.__ror__(int, str), int.__or__(1, 2))
print(P.x.__name__, P.x.__isabstractmethod__, hasattr(property(), "__name__"), staticmethod(lambda: 5).__call__())
print([bool(t.__flags__ >> b & 1) for t in (P, int, bool, list, tuple, dict, str, bytes, ValueError, type, Deep) for b in (8, 9, 10, 24, 25, 26, 27, 28, 29, 30, 31, 5, 6)])
print(len.__self__.__name__, [].append.__self__)
tell(NotImplemented.__bool__)
