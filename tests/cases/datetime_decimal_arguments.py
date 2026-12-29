# What date, time, datetime and Decimal refuse, and with which error.
import datetime as D, decimal as d, copy
utc = D.timezone.utc
def show(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
x, y, z = D.date(2020, 2, 29), D.time(1, 2, 3), D.datetime(2020, 2, 29, 1, 2, 3)
for f in (lambda: D.date(2**40, 1, 1), lambda: D.date(1, 10**30, 1), lambda: D.time(2**70), lambda: D.date.fromordinal(10**30), lambda: D.date.fromordinal(0), lambda: D.date.fromordinal(2**31 - 1),
          lambda: D.date.fromisocalendar(2**70, 1, 1), lambda: D.date.fromisocalendar(0, 1, 1), lambda: D.date.fromisocalendar(2020, 60, 1), lambda: D.date.fromisocalendar(2020, 6, 9), lambda: D.date.fromisocalendar("a", 1, 1), lambda: D.date.fromisocalendar(1, 1.5, 1),
          lambda: D.date.fromordinal("a"), lambda: D.date("a", 1, 1), lambda: D.date(2020, 1.5, 1), lambda: D.time(1).isoformat("x"), lambda: D.time(1).isoformat(0),
          lambda: z.isoformat(" ", "x"), lambda: z.isoformat("ab"), lambda: z.isoformat(1), lambda: z.isoformat(" ", 1), lambda: x.replace(None), lambda: x.replace(month=None), lambda: x.replace(year=2021), lambda: x.replace(2024), lambda: y.replace(None), lambda: y.replace(5, tzinfo=None),
          lambda: y.replace(microsecond=9, fold=1), lambda: y.replace(fold=2), lambda: z.replace(None), lambda: z.replace(2024, 3), lambda: z.replace(tzinfo=utc, fold=1), lambda: z.replace(tzinfo=5), lambda: x - z, lambda: x.__sub__(z), lambda: z - x, lambda: x - D.date(2020, 1, 1),
          lambda: x.isocalendar(), lambda: x.isocalendar()[1], lambda: copy.replace(x, day=1), lambda: copy.replace(z, hour=9), lambda: x + 1, lambda: x < z, lambda: x == z, lambda: D.timedelta(1) / 0, lambda: D.timedelta(1) // D.timedelta(0), lambda: divmod(D.timedelta(5), D.timedelta(2)), lambda: 5 % D.timedelta(1)):
    show(f)
D1 = d.Decimal
for f in (lambda: D1("abc"), lambda: D1(1) / 0, lambda: D1(0) / 0, lambda: D1(1) % 0, lambda: D1(1) // 0, lambda: D1(0) // 0, lambda: D1("sNaN") + 1, lambda: D1("NaN") < 1, lambda: D1(10) ** 10**30, lambda: D1("1e999999") * 10**9, lambda: D1("1e999999") * D1("1e99"),
          lambda: D1("1.5").quantize(D1("1e-50")), lambda: D1(-1).sqrt(), lambda: D1(-1).ln(), lambda: D1(0) ** 0, lambda: D1(0) ** -1, lambda: D1(10**40) // 1, lambda: D1(1).quantize(D1("0.1"), rounding="x"), lambda: D1(1).quantize(D1("0.1"), rounding=0), lambda: D1("1.5").to_integral_value(rounding=5),
          lambda: D1("1.5").quantize(D1(1), rounding=d.ROUND_UP), lambda: D1(1).sqrt(5), lambda: D1(1).compare(2, 3), lambda: D1(1).exp(context=0), lambda: D1("1.5").normalize(d.Context(prec=1)), lambda: d.Context(prec=2).divide(1, 3), lambda: d.Context(prec=2).divide(1, 0), lambda: int(D1("inf")), lambda: int(D1("nan")),
          lambda: D1(1).logical_and(2), lambda: D1((0, (1, 2), 3)), lambda: D1((0, (1, 12), 3)), lambda: D1([1]), lambda: D1(1.5), lambda: D1(None), lambda: D1("Infinity") - D1("Infinity"), lambda: D1("Infinity") * 0, lambda: round(D1("1.25"), 1), lambda: round(D1("2.5")), lambda: D1("1.5").__round__(None)):
    show(f)
with d.localcontext() as c:
    c.traps[d.Inexact] = True
    show(lambda: D1(1) / 3); 
    c.traps[d.FloatOperation] = True; show(lambda: D1(1) < 1.5); show(lambda: D1(1.5))
try: D1("abc")
except d.InvalidOperation as e: print(e.args, type(e).__mro__[1].__name__)
for v in ((0,(1,2)),(0,(1,12),3),(2,(1,),0),(0,(1,),"x"),(0,[1],0),(0,(1,),"F"),[0,(1,),0],(0,5,0),(0,("a",),0),("0",(1,),0),(0,(1,),1.5),{},b"1",1j,(0,(),0),(0,(-1,),0)): show(lambda: D1(v))
show(lambda: float(D1("sNaN"))); show(lambda: D1("nan").as_integer_ratio()); show(lambda: D1("1") + 1.5); show(lambda: D1("1") < "a"); show(lambda: D1.from_float("a")); show(lambda: d.getcontext().create_decimal("x")); show(lambda: d.Context(prec=0)); show(lambda: d.Context(rounding="x")); show(lambda: d.Context(prec="a"))
show(lambda: d.getcontext().sqrt("a")); show(lambda: d.getcontext().add(1.5, 1)); show(lambda: setattr(d.getcontext(), "prec", -1)); show(lambda: setattr(d.getcontext(), "foo", -1)); show(lambda: d.getcontext()); show(lambda: d.setcontext(5)); show(lambda: format(D1(1), "x")); show(lambda: format(D1("1234.5"), ",.2f"))

class A:
    def __init__(s, v): s.v = v
    def __eq__(s, o): return s.v == o.v if isinstance(o, A) else NotImplemented
print(A(1).__ne__(A(1)), A(1).__ne__(A(2)), A(1).__ne__(3), object().__ne__(1), x.__ne__(D.date(2020, 1, 2)), D1(1).__ne__(2))
