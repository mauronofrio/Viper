print(7 // 2, -7 // 2, 7 % -3, -7 % 3, 7.5 // 2, -7.5 % 2, divmod(-7, 2), 2 ** 10, 2 ** -1, 2 ** 0.5, 10 ** 20, (-2) ** 3, 0 ** 0)
print(2 ** 64, 2 ** 63 - 1, -2 ** 63, 9223372036854775807 + 1, -9223372036854775808 - 1, 4611686018427387904 * 2, 3 ** 100, -(2 ** 70))
a = 123456789012345678901234567890; b = 987654321098765432109876543210
print(a * b, b // a, b % a, -b // a, -b % a, a - b, a & b, a | b, a ^ b, ~a, a << 13, b >> 40, -b >> 40, a / b, b / 7, float(a), a > b, a == a + 0, hash(5), a % 10 ** 9, divmod(b, 10 ** 15))
print(len(str(2 ** 5000)), str(7 ** 300)[:20], pow(3, 1000, 10 ** 9 + 7), pow(3, -1, 7), int("123456789" * 5) // 987654321, -a & 0xFFFF, (1 << 100) - 1, bin(1 << 70), hex(a))
print(round(2.5), round(3.5), round(-2.5), round(2.675, 2), round(1234, -2), round(1.005, 2), round(5.0), round(1e20), round(0.5), round(12.345, 1), round(15, -1), round(25, -1))
print(int(3.99), int(-3.99), int(1e20), abs(-5), abs(-2.5), sum([0.1] * 10), sum([1, 2.5]), max(1, 2.0), min(3, 1.5), 5 / 2, 6 / 3, 1e308 * 10, True + True, True & False, True | False, not 0, 5 and 0, 0 or "x", None or 3)
print(1 == 1.0, 1 == True, hash(1) == hash(1.0), 2 ** 53 == 2.0 ** 53, 2 ** 53 + 1 == 2.0 ** 53, 0.1 + 0.2 == 0.3, 1 < 2 < 3, 1 < 3 < 2, float("nan") == float("nan"), 10 ** 400 > 1e300)
print({1: "a", 1.0: "b", True: "c"}, (5).bit_length(), (0.5).is_integer(), (3).__add__(4), 0x1F, 0o17, 0b101, 1_000, 5 .real, (255).to_bytes(2, "big"), int.from_bytes(b"\x01\x00", "big") if hasattr(int, "from_bytes") else 256)
import math
print(math.pi, math.sqrt(16), math.floor(-2.5), math.ceil(2.1), math.gcd(12, 18), math.factorial(20), math.log(8, 2), math.log2(8), math.log10(1000), math.sin(1), math.hypot(3, 4), math.isqrt(10 ** 30), math.comb(50, 25), math.inf, math.trunc(-2.7), math.fsum([0.1] * 10), math.prod([1, 2, 3]), math.isclose(0.1 + 0.2, 0.3), math.degrees(math.pi), math.lcm(4, 6), math.atan2(1, 1), math.exp(1), math.copysign(1, -0.0), math.factorial(25))
for f in (lambda: math.sqrt(-1), lambda: 1 % 0, lambda: 1.0 // 0, lambda: 1 / 0, lambda: 1 << -1, lambda: math.log(0), lambda: int(float("inf")), lambda: 0 ** -1, lambda: float(10 ** 400)):
    try: f()
    except Exception as e: print(type(e).__name__, e)
n = 27; steps = 0
while n != 1: n = n // 2 if n % 2 == 0 else 3 * n + 1; steps += 1
print(steps)
x = 5; x += 1; x -= 2; x *= 3; x //= 5; x **= 3; x <<= 2; x |= 1; x ^= 3; x &= 0xFF; x >>= 1; x %= 7; print(x); x /= 2; print(x)
import random
random.seed(42); print([random.randint(1, 100) for _ in range(5)], random.random(), random.choice("abcdef"), random.sample(range(100), 5), random.uniform(1, 2), random.gauss(0, 1), random.choices([1, 2, 3], k=4)); l = list(range(10)); random.shuffle(l); print(l)
