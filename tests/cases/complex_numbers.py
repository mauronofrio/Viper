import cmath, numbers, math, operator
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
z, w = 3 + 4j, -1.5 - 2j; nan, inf = float("nan"), float("inf")
print(z, w, 1j, -1j, 0j, -0j, complex(0, -0.0), complex(-0.0, 1), complex(nan, inf), complex(1e300, 1e-300), 1e16 + 1e22j, [z], {z: 1}, f"{z}")
for op in (operator.add, operator.sub, operator.mul, operator.truediv, operator.pow, operator.eq, operator.ne):
    print([repr(op(a, b)) for a in (z, w, 2, 1.5, True, 10 ** 20) for b in (w, z, 3, 0.5, True) if isinstance(a, complex) or isinstance(b, complex)])
for f in (lambda: z // 2, lambda: z % 2, lambda: divmod(z, 1), lambda: z < w, lambda: 1 < z, lambda: z / 0, lambda: 0j ** -1, lambda: 0j ** 1j, lambda: 0j ** 0, lambda: z ** 0, lambda: z ** 200, lambda: (1e200 + 1j) ** 2, lambda: (1e200 + 1j) ** 2.5, lambda: z ** -3, lambda: (-8) ** 0.5, lambda: (-8.0) ** (1 / 3), lambda: pow(z, 2, 3), lambda: int(z), lambda: float(z), lambda: round(z), lambda: ~z, lambda: math.sqrt(z), lambda: abs(z), lambda: abs(complex(1e308, 1e308)), lambda: z + "a", lambda: "a" * z, lambda: [1][z], lambda: max(z, w), lambda: sum([z, w, 1]), lambda: +z, lambda: -z, lambda: bool(0j), lambda: z.real, lambda: z.imag, lambda: z.conjugate(), lambda: z.__add__(1), lambda: z.__radd__("x"), lambda: z.__complex__()): t(f)
for a in ("1+2j", " ( -1.5e3-2J ) ", "j", "-j", "+1", "3j", "nan+infj", "1e5-.5j", "", "1+", "1 + 2j", "()", "1j+2", "1_0+2_0j", "x", "1+2", "(1+2j", "infinityj", "1.e1j"): t(lambda: complex(a))
class C:
    def __complex__(self): return 5 + 1j
class F:
    def __float__(self): return 2.5
class S(complex):
    def norm(self): return self.real ** 2 + self.imag ** 2
for f in (lambda: complex(), lambda: complex(1), lambda: complex(1, 2), lambda: complex(1j, 1j), lambda: complex(real=2, imag=3.5), lambda: complex(C()), lambda: complex(F(), F()), lambda: complex("1", 2), lambda: complex(1, "2"), lambda: complex(None), lambda: complex([]), lambda: S(1, 2), lambda: S(1, 2).norm(), lambda: S(1, 2) + 1, lambda: type(S(3, 4) * 2).__name__, lambda: abs(S(3, 4))): t(f)
print(hash(z) == hash(3 + 4j), hash(2 + 0j) == hash(2), {2: "a"}[2 + 0j], z == 3, 3 + 0j == 3, 3 == 3 + 0j, 10 ** 20 + 0j == 10 ** 20, (1 + 0j) == True, z in [1, z], z != None, hash(1.5 + 2j), hash(-1j))
for s in ("", ".2f", "+.3e", "20", "<20", "^20.1f", ",.1f", "g", ".3g", ".3", "e", "*>25", " .1f", "#g"): print(f"[{format(z, s)}]", f"[{format(1.5j, s)}]", f"[{format(w, s)}]")
for s in ("05", "=20", "d", "x", "s"): t(lambda: format(z, s))
print("%s %r" % (z, z), str(z), isinstance(z, complex), isinstance(z, numbers.Complex), isinstance(z, numbers.Real), isinstance(1, complex), isinstance(1.5, numbers.Complex), type(z), complex.__name__, isinstance(z, (int, complex)))
t(lambda: "%d" % z); t(lambda: "%f" % z)
x = 1j; x += 2; x *= x; print(x); print((1 + 2j).imag, -2j, -(2 + 3j), 2 - 3j, -1 - 1j, 1.5j.real)
P = [0j, 1 + 0j, 1j, -1 + 0j, -1j, 0.5 + 0.5j, 2 - 3j, -2.5 + 1e-3j, 1e-9 + 1e-9j, 1e160 + 1e160j, 700 + 1j, 1e-320j, complex(inf, 1), complex(-inf, nan), complex(nan, 2), complex(1, inf), complex(-inf, inf), complex(-0.0, -0.0), complex(-1, -0.0)]
for n in "sqrt exp log log10 sin cos tan sinh cosh tanh asin acos atan asinh acosh atanh phase polar isnan isinf isfinite".split():
    for p in P:
        try: r = getattr(cmath, n)(p)
        except Exception as e: r = f"{type(e).__name__} {e}"
        if isinstance(r, complex): r = f"{r.real!r},{r.imag!r}"
        elif isinstance(r, tuple): r = list(r)
        print(n, p, r)
print(cmath.rect(2, 1), cmath.rect(2, 0), cmath.log(8, 2), cmath.log(z, 1j), cmath.isclose(1 + 1j, 1 + 1.0000000001j), cmath.isclose(1, 2, abs_tol=2), cmath.pi, cmath.e, cmath.tau, cmath.inf, cmath.nanj, cmath.infj, cmath.sqrt(-1), cmath.exp(1), cmath.phase(-1.0))
