# What a call says when * or ** is given the wrong thing: with the name of the function.
import functools
import os.path


class A:
    def m(self, *a, **k): return a, k

    def __call__(self, **k): return k


def f(*a, **k): return a, k


def outer():
    def inner(a=1, b=2): return a, b
    return inner


class Q:
    def __getitem__(self, i):
        if i > 2: raise IndexError
        return i


p = functools.partial(f, 1)
for g in (lambda: f(*1), lambda: f(**2), lambda: f(*None), lambda: A().m(*3), lambda: A().m(**[1]), lambda: outer()(**5), lambda: print(*4), lambda: dict(**7), lambda: [].append(*8), lambda: "a".join(**9),
          lambda: f(a=1, **{"a": 2}), lambda: A().m(b=1, **{"b": 2}), lambda: f(**{1: 2}), lambda: A(*1), lambda: A(**1), lambda: os.path.join(*5), lambda: f(*Q()), lambda: f(*A()), lambda: outer()(c=1, **{"a": 1}),
          lambda: f(1, *[2], x=1, **{"y": 2}), lambda: len(*2.5), lambda: f(*"ab"), lambda: f(*{"k": 1}), lambda: int(**{"a": 1}, **{"a": 2})):
    try:
        print(g())
    except TypeError as e:
        print(e)
