# int() with a base, __getstate__ that is not a plain method, a class that refuses [].
import array
for x in (memoryview(b"100"), array.array("B", b"100"), 5.0, None):
    try: print(int(x, 2))
    except Exception as e: print(type(e).__name__, e)
    try: print(int(x))
    except Exception as e: print(type(e).__name__, e)
try: int(memoryview(b"100"), 2)
except TypeError as e: print(e)
try: int("z")
except ValueError as e: print(e)
import copy, pickle
class C3(list):
    @classmethod
    def __getstate__(cls): return {"a": 1}
class C4:
    @staticmethod
    def __getstate__(): return {"a": 1}
for c in (C3, C4):
    print(copy.copy(c()).a, [pickle.loads(pickle.dumps(c(), p)).a for p in range(6)])
class N(tuple): __class_getitem__ = None
def t(f):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
t(lambda: N[int])
