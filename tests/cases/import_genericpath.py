import genericpath

print(genericpath.commonprefix(["abc", "abd"]), genericpath.exists("."), genericpath._splitext("a.b", "/", None, ".") if callable(genericpath._splitext) else None)
s = staticmethod(len)
print(callable(s), s([1]))
import calendar
import timeit
print(callable(calendar.main), callable(timeit.main))
