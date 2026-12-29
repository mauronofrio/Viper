import io
import contextlib
import timeit

data = [3, 1, 2]
print(timeit.timeit("sorted(data)", globals=globals(), number=5) > 0, timeit.timeit("x = y + 1", "y = 1", number=3) >= 0, timeit.timeit(lambda: None, number=3) >= 0)
print(len(timeit.repeat("pass", repeat=3, number=2)), timeit.Timer("a.append(1)", "a = []").autorange()[0] > 1)
for bad in (lambda: timeit.Timer("1 +"), lambda: timeit.Timer(5), lambda: timeit.Timer("pass", 5), lambda: timeit.Timer("nope").timeit(1)):
    try:
        bad()
    except (SyntaxError, ValueError, NameError) as e:
        print(type(e).__name__, e if not isinstance(e, SyntaxError) else "")
out = io.StringIO()
with contextlib.redirect_stdout(out):
    timeit.main(["-n", "3", "-r", "2", "-s", "a = 1", "a + 1"])
print(out.getvalue().split(",")[0])
