from abc import ABC, abstractmethod
class P:
    def __getattr__(self, n): raise AttributeError(n)
class Q:
    def __getattr__(self, n): raise ValueError(n)
class A(ABC):
    K = P()
    @abstractmethod
    def f(self): ...
class B(A):
    Z = P()
    def f(self): return 1
print(A.__abstractmethods__, B().f(), B.__abstractmethods__)
try:
    class C(ABC): q = Q()
except ValueError as e: print("ValueError", e)
