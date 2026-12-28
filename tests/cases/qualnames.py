import re
class A:
    class B:
        def m(self): return lambda: 0
        x = [lambda: 1][0]
    def g(self): yield 1
    @staticmethod
    def s(a): pass
    @classmethod
    def c(cls): pass
def outer():
    def inner():
        class L: pass
        return L
    return inner
def glob():
    global made
    def made(): pass
glob()
at = lambda o: re.sub("0x[0-9A-Fa-f]+", "@", repr(o))
for o in (A, A.B, A.B.m, A.B().m(), A.B.x, A.g, A.s, A.c, outer, outer(), outer()(), made): print(o.__qualname__, o.__name__, o.__module__, at(o))
print(at(A.B()), at(A().g()), at(outer()()()), at(A.B().m), at(x for x in ()))
for f in (lambda: A.s(), lambda: A.B().m(1), lambda: outer()(1), lambda: A.s(1, b=2)):
    try: f()
    except TypeError as e: print(e)
class Q: __qualname__ = "Other.Name"
print(Q, Q.__qualname__, "__qualname__" in Q.__dict__); A.g.__qualname__ = "Z"; print(at(A.g)); outer.__name__ = "nn"; print(at(outer), outer.__name__)
