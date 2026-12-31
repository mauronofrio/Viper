"""x in y where y is no container."""


class NoIter: pass
class Bad:
    def __iter__(self): raise TypeError("mine")
class Worse:
    def __iter__(self): raise ValueError("mine")
class Odd:
    def __iter__(self): return 5
class Items:
    def __getitem__(self, i): return [1, 2][i]
class Meta(type):
    def __iter__(cls): return iter("ab")
class K(metaclass=Meta): pass


for y in 5, 1.5, None, len, int, NoIter(), NoIter, Bad(), Worse(), Odd(), Items(), K, iter([1]), (i for i in (1, 2)), map(int, "12"), range(3), zip([1]):
    for x in 1, "a", 9:
        try:
            print(x in y, end=" ")
        except Exception as e:
            print(type(e).__name__, e, repr(e.__context__), end=" ")
    print()
try:
    1 not in 5
except TypeError as e:
    print(e)
