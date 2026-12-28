import decimal, random, hashlib
from decimal import *

r = random.Random(5)
MODES = [ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_DOWN, ROUND_UP, ROUND_CEILING, ROUND_FLOOR, ROUND_05UP]


def number():
    k = r.randrange(12)
    if k == 0:
        return Decimal(r.choice(["0", "-0", "0.00", "-0E+3", "1", "10", "1E+2", "0E-5"]))
    if k == 1:
        return Decimal(r.choice(["NaN", "Infinity", "-Infinity", "-NaN12"]))
    n = r.randrange(1, (8, 40, 16)[k % 3])
    return Decimal((r.randrange(2), tuple(r.randrange(10) for _ in range(n)), r.choice([0, 0, -1, -2, -3, -n, 2, -r.randrange(30), r.randrange(12)])))


def attempt(f, *a):
    try:
        return repr(f(*a))
    except Exception as e:
        return type(e).__name__


h = hashlib.md5()
shown = 0
for prec, emax in ((28, 999999), (5, 999), (9, 12), (1, 3), (17, 999999)):
    for mode in MODES:
        for traps in ((), (InvalidOperation, DivisionByZero, Overflow), (InvalidOperation,), (DivisionByZero,)):
            with localcontext(Context(prec=prec, rounding=mode, Emin=-emax, Emax=emax, traps=list(traps))) as c:
                for _ in range(12):
                    a, b = number(), number()
                    for name, f in (("+", lambda: a + b), ("-", lambda: a - b), ("*", lambda: a * b), ("/", lambda: a / b), ("neg", lambda: -a), ("pos", lambda: +a),
                                    ("abs", lambda: abs(a)), ("q", lambda: a.quantize(b)), ("cent", lambda: a.quantize(Decimal("0.01"))), ("<", lambda: a < b),
                                    ("<=", lambda: a <= b), (">", lambda: a > b), (">=", lambda: a >= b), ("==", lambda: a == b), ("!=", lambda: a != b),
                                    ("+i", lambda: a + 7), ("i-", lambda: 7 - a), ("*b", lambda: a * True), ("big", lambda: a * 10**30), ("f", lambda: format(a, ".2f")),
                                    ("f,", lambda: format(a, ",.3f")), ("f0", lambda: format(a, ".0f")), ("round", lambda: round(a, 1)), ("up", lambda: a.quantize(Decimal(1), ROUND_UP))):
                        c.clear_flags()
                        out = f"{prec} {mode} {a!r} {name} {b!r} = {attempt(f)} {sorted(s.__name__ for s, on in c.flags.items() if on)}"
                        h.update(out.encode())
                        if r.random() < 0.002:
                            print(out)
print(h.hexdigest())
for s in ("12.50", "-3", "+4.", ".5", "1_000.5", " 7 ", "1e5", "0012.300", "-0.0", "", ".", "1.2.3", "٣.٥", "9" * 45, "0." + "1" * 45, "-", "1 2"):
    print(repr(s[:20]), attempt(Decimal, s))
print([hash(Decimal(x)) == hash(y) for x, y in (("1.5", 1.5), ("3", 3), ("-1", -1), ("0.25", 0.25), ("1E+30", 10**30), ("-2.50", -2.5), ("0", 0))])
print(Decimal("1.1") == 1.1, Decimal("0.5") == 0.5, Decimal("2") > 1.5, attempt(lambda: Decimal(1) + 1.5), {Decimal("1.0"): 1}[1])


class Money(Decimal):
    def __repr__(self): return f"Money({self})"


m = Money("3.10")
print(m, repr(m), m + 1, type(m + m).__name__, type(m).__name__, m < 4, sum([m, Decimal("1.15")]), f"{m:.1f}", f"{Decimal('-1234567.891'):,.2f}", f"{Decimal('-0.001'):.2f}")
print(Decimal(2).sqrt(), Decimal(1) / 7, Decimal(2) ** Decimal("0.5"), Decimal(10).ln(), Decimal("7.5") // 2, Decimal("7.5") % 2, divmod(Decimal(-7), 2))
print(max(Decimal("1.5"), Decimal("1.50")), sorted([Decimal("2.1"), Decimal("-1"), Decimal("2.01")]), Decimal("1.20").normalize(), Decimal(5).as_integer_ratio())
c = getcontext()
print(c.flags[Inexact], c.prec)
c.prec = 6
print(Decimal(1) / 3, Decimal("1.23456789") + 0)
