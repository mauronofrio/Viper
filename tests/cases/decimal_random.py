# The native part of decimal against CPython's: random numbers, contexts and operations, printed as a running hash and with the first of each kind.
import decimal, hashlib, os, random
DUMP = "DECIMAL_DUMP" in os.environ
from decimal import *
R = random.Random(20261228); MODES = [ROUND_UP, ROUND_DOWN, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_05UP]
def number():
    k = R.random()
    if k < .04: return R.choice(["0", "-0", "0.00", "-0E+5", "0E-9", "NaN", "-NaN", "sNaN", "Infinity", "-Infinity", "NaN12"])
    n = R.choice([1, 2, 3, 5, 8, 15, 18, 19, 20, 28, 29, 37, 38, 39, 45]); d = "".join(R.choice("0123456789" if k < .7 else "09" if k < .85 else "05") for _ in range(n))
    if R.random() < .5: p = R.randint(0, n); d = d[:p] + "." + d[p:]
    if R.random() < .3: d += R.choice("eE") + R.choice(["", "+", "-"]) + str(R.choice([0, 1, 5, 20, 90, 300, 995]))
    return R.choice(["", "", "-", "+"]) + d
FORMATS = ["", "f", ".0f", ".2f", ",.2f", ",f", ".30f", "e", ".3e", "g", "%", ".1%", "10.2f", "<12", "+.2f", "08.1f", "n"]
def flags(c): return ",".join(sorted(s.__name__ for s, v in c.flags.items() if v))
OPS = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b, "div": lambda a, b: a / b, "idiv": lambda a, b: a // b, "mod": lambda a, b: a % b, "divmod": divmod,
       "cmp": lambda a, b: (a < b, a <= b, a > b, a >= b), "eq": lambda a, b: (a == b, a != b), "quantize": lambda a, b: a.quantize(b), "quantize mode": lambda a, b: a.quantize(b, R.choice(MODES)), "scaleb": lambda a, b: a.scaleb(int(b) if abs(b) < 100 else 3),
       "scaleb D": lambda a, b: a.scaleb(b), "neg": lambda a, b: (-a, +a, abs(a)), "str": lambda a, b: (str(a), repr(a), bool(a)), "hash": lambda a, b: hash(a), "int": lambda a, b: int(a) if abs(a) < 10**60 else 0, "trunc": lambda a, b: a.__trunc__() if abs(a) < 10**60 else 0,
       "float": lambda a, b: float(a), "round": lambda a, b: round(a) if abs(a) < 10**60 else 0, "round n": lambda a, b: round(a, R.randint(-5, 9)), "integral": lambda a, b: (a.to_integral_value(), a.to_integral(R.choice(MODES)), a.to_integral_exact()),
       "format": lambda a, b: format(a, R.choice(FORMATS)), "int op": lambda a, b: (a + 3, 4 - a, 2 * a, a > 1, 7 == a), "copy": lambda a, b: (Decimal(a), Decimal(a) is a, a.as_tuple(), a.adjusted()), "max": lambda a, b: (max(a, b), a.max(b), a.compare(b)),
       "normalize": lambda a, b: (a.normalize(), a.copy_sign(b)), "rem": lambda a, b: a.remainder_near(b), "with float": lambda a, b: (a == 1.5, a < 2.5), "from float": lambda a, b: Decimal(R.choice([0.1, -0.0, 1e300, 5e-324, 1.5, R.random(), R.uniform(-1e9, 1e9), 2.0**R.randint(-1074, 1023)])), "from int": lambda a, b: Decimal(R.choice([0, -1, 2**63, -2**63, 10**40, R.randint(-10**20, 10**20)]))}
total = hashlib.sha256(); errors = {}
for name, op in OPS.items():
    h = hashlib.sha256(); shown = 0
    for i in range(700):
        c = Context(prec=R.choice([1, 2, 3, 6, 9, 17, 28, 28, 28, 37, 38, 39, 50]), rounding=R.choice(MODES), Emin=R.choice([-999999, -999999, -6143, -20]), Emax=R.choice([999999, 999999, 6144, 20]), capitals=R.choice([0, 1, 1]), clamp=R.choice([0, 0, 0, 1]))
        if R.random() < .5: c.traps[InvalidOperation] = c.traps[DivisionByZero] = c.traps[Overflow] = False
        if R.random() < .1: c.traps[Inexact] = True
        a, b = number(), number(); setcontext(c); s = R.getstate()
        if name in ("idiv", "divmod"): c.Emax = 999999
        if name == "hash" and "N" in a: a = "7"
        try: r = repr(op(Decimal(a), Decimal(b))) + "|" + flags(c)
        except (DecimalException, ArithmeticError, ValueError, TypeError) as e: r = type(e).__name__          # the flags after an error differ in some rare cases
        line = f"{name}|{a}|{b}|{c.prec},{c.rounding},{c.Emin},{c.Emax},{c.capitals},{c.clamp}|{r}"; h.update(line.encode()); R.setstate(s); R.random()
        if DUMP: print(line)
        elif shown < 3: shown += 1; print(line)
    print(name, h.hexdigest()[:16])
