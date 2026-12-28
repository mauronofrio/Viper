class cached(property):
    def __init__(self, fget, name=None, doc=None):
        super().__init__(fget, doc=doc)
        self.__name__ = name or fget.__name__

    def __set__(self, obj, value): obj.__dict__[self.__name__] = value

    def __get__(self, obj, type=None):
        if obj is None:
            return self
        v = obj.__dict__.get(self.__name__, self)
        if v is self:
            v = self.fget(obj)
            obj.__dict__[self.__name__] = v
        return v

    def __delete__(self, obj): del obj.__dict__[self.__name__]


class plain(property): pass


class classproperty(property):
    def __get__(self, obj, owner): return self.fget(owner)


class A:
    def __init__(self): self.n = 0

    @cached
    def x(self):
        "doc of x"
        self.n += 1
        return self.n

    @plain
    def y(self):
        "doc y"
        return self.n * 10

    @y.setter
    def y(self, v): self.n = v

    @y.deleter
    def y(self): self.n = -1

    @plain
    def ro(self): return "ro"

    @classproperty
    def who(cls): return cls.__name__


class B(A):
    @property
    def ro(self): return "B" + super().ro

    @A.y.getter
    def y(self): return "got"


a = A()
print(a.x, a.x, a.n); a.x = 50; print(a.x); del a.x; print(a.x)
print(a.y); a.y = 4; print(a.y); del a.y; print(a.y, A.y.fset is not None, A.y.fdel is not None, type(A.y).__name__, isinstance(A.x, property))
print(A.x.__doc__, A.y.__doc__, A.x.fget.__name__, A.x.__name__, A.who, a.who, B.who, B().ro)
for f in (lambda: setattr(a, "ro", 1), lambda: delattr(a, "ro")):
    try:
        f()
    except AttributeError as e:
        print(e)
b = B(); b.y = 3; print(b.n, b.y, type(B.y).__name__)
p = plain(lambda s: 1, None, None, "given"); print(p.__doc__, p.fget(0), p.fset, property().fget, callable(p.getter))
print(property.__get__(A.y, a), property(lambda s: s.n).__get__(a, A), A.y.__get__(None, A) is A.y); property.__set__(A.y, a, 9); print(a.n)
import inspect
print(inspect.isdatadescriptor(A.y), [n for n, v in inspect.getmembers(A, lambda o: isinstance(o, property))])
