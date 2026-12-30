# sys.getsizeof, __sizeof__, __basicsize__
import sys
from fractions import Fraction


class A: pass
class S0: __slots__ = ()
class S2: __slots__ = ("a", "b")
class S3(S2): __slots__ = ("c",)
class SD(S2): pass
class I(int): pass
class L(list): pass
class T(tuple): pass
class St(str): pass
class E(Exception): pass


def f(): pass
def g(): yield


class Own:
    def __init__(self, n): self.n = n
    def __sizeof__(self): return self.n


class Slim:
    __slots__ = ()
    def __sizeof__(self): return 100


for v in (0, 1, -1, 2**29, 2**30 - 1, 2**30, 2**60, -2**60, 2**63, 2**200, True, False, None, ..., NotImplemented, 1.5, 2j, "", "a", "abc" * 9, "èè", "€", "€ab", "😀", "a😀", b"", b"abc", bytearray(), (), (1,), (1, 2, 3), [], {}, {"a": 1},
          {str(i): i for i in range(5)}, {str(i): i for i in range(6)}, {str(i): i for i in range(11)}, {str(i): i for i in range(200)}, {1: 2}, {i: i for i in range(100)}, set(), {1}, {1, 2, 3, 4}, frozenset(), frozenset([1, 2]), range(5), slice(1), A(), S0(), S2(), S3(), I(5), f, print, sys):
    print(type(v).__name__, sys.getsizeof(v))
s = set()
for i in range(40): s.add(i); print(sys.getsizeof(s), end=" ")
print()
print(sys.getsizeof([0] * 10), sys.getsizeof(list(range(20))), (5).__sizeof__(), "ab".__sizeof__(), (1, 2).__sizeof__(), [].__sizeof__(), {}.__sizeof__(), A().__sizeof__(), sum(map(sys.getsizeof, (1, "a", 2.0))))
print(sys.getsizeof(Own(100)), sys.getsizeof(Slim()), sys.getsizeof(Own("x"), 7))
for x in ("a", -1, 2.5, None):
    try: print(sys.getsizeof(Own(x)))
    except Exception as e: print(type(e).__name__, e)
for t in (int, bool, float, complex, str, bytes, bytearray, tuple, list, dict, set, frozenset, object, range, slice, A, S0, S2, S3, I, L, T, Exception, OSError, E): print(t.__name__, t.__basicsize__, t.__itemsize__)
