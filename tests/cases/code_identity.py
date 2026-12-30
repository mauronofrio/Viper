import sys
def f(a): return sys._getframe()
def g(a): return a
def mk():
    def h(): pass
    return h
x, y = mk(), mk()
print(f.__code__ == f.__code__, f.__code__ is f.__code__, x.__code__ == y.__code__, x.__code__ is y.__code__, f.__code__ == g.__code__, f(1).f_code == f.__code__, f(1).f_code is f.__code__, len({f.__code__, f(1).f_code, g.__code__}))
def gen(): yield
print(gen().gi_code is gen.__code__, gen().gi_frame.f_code is gen.__code__, gen().gi_frame.f_code == gen.__code__)
class A:
    def m(self): return sys._getframe().f_code
print(A().m() is A.m.__code__, A.m.__code__.co_varnames, A().m().co_varnames)
