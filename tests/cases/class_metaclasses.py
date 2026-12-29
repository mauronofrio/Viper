# Which metaclass a class gets from its bases, the identity of methods, and an instance without its __dict__.
import sys
def show(f):
    try: r = f()
    except Exception as e: print(type(e).__name__, e)
    else: print(r)
class Meta(int):
    def __init__(*a, **k): pass
    def __new__(cls, name, bases, attrs, **kw): return bases, kw
def a():
    class A(0, 1, metaclass=Meta, x=1): pass
    return A
def b():
    class A(None): pass
def c():
    class A(5): pass
class X:
    def __init__(self, *a): self.a = a[:2]
def d():
    class A(X("q")): pass
    return type(A), A.a[0]
def e():
    class A(X, 5): pass
class M1(type): pass
class M2(type): pass
class P1(metaclass=M1): pass
class P2(metaclass=M2): pass
def f():
    class A(P1, P2): pass
def g():
    class A(P1, metaclass=M2): pass
def h():
    class A(P1, metaclass=lambda n, b, d: (n, b)): pass
    return A
def i():
    class A("x"): pass
def j():
    class A(sys): pass
def k():
    class A(len): pass
for q in (a, b, c, d, e, f, g, h, i, j, k): show(q)
class Eq:
    def __init__(self, x): self.x = x
    def f(self): pass
    def __eq__(self, o): return True
    def __hash__(self): raise TypeError("no hash")
s, t = Eq(1), Eq(2)
print(s.f == s.f, s.f == t.f, hash(s.f) == hash(s.f), {s.f: 1}[s.f], [].append == [].append)
class Foo: pass
f = Foo(); f.__dict__["q"] = 1; d = f.__dict__; del f.__dict__; print(d, vars(f)); f.a = 3; print(f.a, f.__dict__, d)
def set5(): f.__dict__ = 5
show(set5)
import io
class Bucket:
    def write(self, s): pass
old = sys.stdin, sys.stdout; sys.stdin = io.StringIO("line\n"); sys.stdout = Bucket(); r = input("q"); sys.stdin, sys.stdout = old; print(r)
import types; print(sorted(set(vars(sys)) ^ set(dir(sys))), sorted(set(vars(types)) ^ set(dir(types))))
