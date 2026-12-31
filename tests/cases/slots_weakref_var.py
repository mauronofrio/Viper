# A class whose namespace has `__weakref__` beside the slot of that name, as SQLModel makes them.
import weakref


class Meta(type):
    def __new__(m, name, bases, ns, **k):
        return super().__new__(m, name, bases, {**ns, "__weakref__": None}, **k)


class Base:
    __slots__ = ("a",)


class A(Base, metaclass=Meta):
    __slots__ = ("__weakref__",)


a = A()
print(A.__weakref__, a.__weakref__, A.__slots__)
print(weakref.ref(a)() is a)
try:
    class B:
        __slots__ = ("x",)
        x = 1
except ValueError as e:
    print(e)
try:
    print(weakref.ref(Base()))
except TypeError as e:
    print(e)
