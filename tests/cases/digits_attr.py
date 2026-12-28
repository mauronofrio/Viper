import sys, os, tempfile, decimal, fractions
def t(f):
    try: print(repr(f())[:80])
    except Exception as e: print(type(e).__name__, e)
big = 10 ** 4300
for f in (lambda: str(big), lambda: len(str(big - 1)), lambda: len(str(1 - big)), lambda: f"{big}", lambda: "%d" % big, lambda: repr([big]), lambda: format(big, ","), lambda: int("1" * 4301), lambda: int("1" * 4300) % 97, lambda: int(" -" + "1_0" * 2200), lambda: int("f" * 5000, 16) % 97, lambda: len(hex(big)), lambda: int("0x" + "f" * 5000, 0) % 97, lambda: len("%x" % big)): t(f)
print(sys.get_int_max_str_digits()); t(lambda: sys.set_int_max_str_digits(100)); sys.set_int_max_str_digits(0); print(len(str(big)), int("1" * 5000) % 97); sys.set_int_max_str_digits(4300)
decimal.getcontext().prec = 5000; print(len(str(decimal.Decimal(1) / 7)), hash(decimal.Decimal(big)) == hash(big)); print(fractions.Fraction(1, 3).limit_denominator(2))
class C:
    z = property(lambda self: 1)
c = C()
def e(f):
    try: f()
    except AttributeError as x: print(x, "|", x.name, x.obj is c or x.obj is C or type(x.obj).__name__)
    except NameError as x: print(x, "|", x.name)
def setz(): c.z = 5
def delq(): del c.q
for f in (lambda: c.foo, lambda: C.foo, lambda: [].foo, lambda: sys.foo, setz, delq, lambda: (5).foo, lambda: undefined_thing, lambda: getattr(c, "bar"), lambda: setattr([], "x", 1)): e(f)
x = AttributeError("m"); print(x.name, x.obj, AttributeError("m", name="n", obj=3).obj)
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a"); open(p, "w").write("hello world"); os.truncate(p, 5); print(open(p).read()); os.link(p, p + "b"); print(open(p + "b").read(), os.stat(p).st_nlink); t(lambda: os.link(p + "zz", p + "c") if os.name == "x" else None)
print(type(os.times()).__name__, os.times().user >= 0, os.times()[1] >= 0, sys.platlibdir, sys._is_gil_enabled())
class S: __slots__ = ("a",)
class D(dict): __slots__ = ()
def e1(): S().b = 1
def e2(): del S().b
def e3(): del S().a
def e4(): object().x = 1
def e5(): D().x = 1
def e6(): del [].x
def e7(): del [].append
def e8(): [].append = 1
def e9(): int.x = 1
def e10(): del S.zz
def e11(): del C().z
for f in (e1, e2, e3, e4, e5, e6, e7, e8, e9, e10, e11): t(f)
