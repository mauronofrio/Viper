import math, random
random.seed(3)
one = [math.sin, math.cos, math.tan, math.exp, math.log, math.log2, math.log10, math.log1p, math.expm1, math.sinh, math.cosh, math.tanh, math.sqrt, math.cbrt, math.erf, math.erfc, math.atan, math.gamma, math.lgamma]
for f in one:
    for _ in range(150):
        x = random.uniform(0.001, 20)
        print(f.__name__, x, f(x))
for _ in range(300):
    x, y = random.uniform(-50, 50), random.uniform(-3, 3)
    print(math.hypot(x, y), math.hypot(x, y, 1.1), abs(x) ** y, math.atan2(x, y), math.fmod(x, y), math.dist((x, y), (1, 2)))
print(math.hypot(), math.hypot(-3), math.gamma(5), math.gamma(-1.5), math.gamma(0.5), math.gamma(170.5), math.hypot(1e200, 1e200), math.hypot(1.7e308, 1.7e308))
for v in (0.0, -1.0, 200.0):
    try: print(math.gamma(v))
    except (ValueError, OverflowError) as e: print(type(e).__name__, e)
