"""Numbers with a fixed count of decimals, in the three ways to write them."""
import math

NUMBERS = [0.0, -0.0, 0.5, 1.5, 2.5, -2.5, 0.125, 0.375, 1.005, 2.675, 1e14, 999999999999999.9, 1e15, 1e15 + 0.5, -1e15, 1e22, 1e300, 5e-324, 1e-10, -1e-3, 0.1 + 0.2, 1234567.891, 99.995, 9.9999999995, math.pi, float("inf"), float("-inf"), float("nan")]


class F(float):
    def __format__(self, spec): return f"<{spec}>"
    def __str__(self): return "F"


for x in NUMBERS:
    for p in 0, 1, 2, 6, 9, 10, 20:
        a, b, c = f"{x:.{p}f}", f"%.{p}f" % x, format(x, f".{p}f")
        assert a == b == c == "{:.{}f}".format(x, p), (a, b, c)
        print(a, end=" ")
    print("%f" % x, "%F" % x, "%.f" % x, "%.*f" % (3, x), "%8.2f|%-9.1f|%+.2f|% .2f|%#.0f|%08.2f" % (x, x, x, x, x, x), f"{x:8.2f} {x:+.2f} {x:,.2f} {x:.2F} {x:.2%} {x:.2e} {x:.2g} {x:.02f}")
for x in F(1.25), True, 7, 10 ** 20:
    print("%.2f" % x, f"{x:.2f}", "%.2f and %.1f" % (x, x), "%(a).1f" % {"a": x})
for bad in "x", None, 1j:
    for f in (lambda: "%.2f" % bad), (lambda: f"{bad:.2f}"):
        try:
            print(f())
        except (TypeError, ValueError) as e:
            print(type(e).__name__, e)
