# Every operation on numbers that are not finite ends, and gives what CPython gives.
import math


def T(f, *a):
    try: return f(*a)
    except Exception as e: return f"{type(e).__name__}: {e}"
for a in (float("nan"), -float("nan"), float("inf"), -float("inf"), 5e-324, 1.7976931348623157e308, -0.0):
    print("value", a, abs(a), bool(a), -a, +a, flush=True)
    for n in (None, 0, 1, -1, -19, 400, -400): print("round", n, T(round, a, n) if n is not None else T(round, a), flush=True)
    for f in (int, float, math.floor, math.ceil, math.trunc, math.isqrt, hex, math.frexp, math.modf, str, float.hex, float.is_integer, float.as_integer_ratio): print(getattr(f, "__name__", f), str(T(f, a))[:60], flush=True)
    for s in ("g", ".3e", ",.2f", "+", "020", "%", "x", "d", "_.1f", "n", ">12", "=12", "z.1f", "F", "010,.1f", "+020,.0f", ".0%"): print(repr(s), str(T(format, a, s))[:60], flush=True)
    for s in ("%d", "%5.1f", "%x", "%g", "%e", "%r", "%010.2f", "%+f"): print(s, str(T(lambda: s % a))[:60], flush=True)
    for b in (0, 1, -2.5, float("inf"), float("nan")):
        for n, f in (("+", lambda: a + b), ("*", lambda: a * b), ("/", lambda: a / b), ("//", lambda: a // b), ("%", lambda: a % b), ("**", lambda: a ** b), ("divmod", lambda: divmod(a, b)), ("fmod", lambda: math.fmod(a, b)), ("<", lambda: a < b), ("max", lambda: max(a, b))): print(n, b, T(f), flush=True)
for n in (2**53, 2**2000, 10**400, 3**700 + 1, 10**308, 2**1024 - 1, 0, -1, -10**400, 2.5):
    for f in (math.log, math.log2, math.log10, math.log1p, math.sqrt): print(f.__name__, str(n)[:12], T(f, n))
print(math.log(8, 2), math.log(10**400, 10), T(math.log, 5, 1), T(math.log2, "a"), math.isqrt(10**400) == 10**200)
