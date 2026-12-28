class C:
    x = 1
    def m(self): pass


def g(): yield


lost = []
for v in (object, C, C(), int, 5, 2.5, "s", b"b", [1], (1,), {1: 2}, {1}, range(3), None, len, C.m, C().m, g(), ValueError("x"), ValueError, type, property(), slice(1), 1j, bytearray(b"x"), memoryview(b"x"), frozenset(), NotImplemented, ..., iter([]), {}.keys(), super(C, C()), staticmethod(len), classmethod(len)):
    for n in dir(v):
        if not hasattr(v, n):
            lost.append((type(v).__name__, n))
print([x for x in lost if x not in (("type", "__abstractmethods__"), ("type", "__annotations__"), ("property", "__name__"))])
c, d = C(), C()
print(c.__ge__(d), object.__lt__(c, d), c.__le__(d) is NotImplemented, C.__ge__(c, d))
try:
    c < d
except TypeError as e:
    print(e)
print((5).__ge__(4), "a".__lt__("b"), [1].__gt__([0]), (5).__ge__("a"))
