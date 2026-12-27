import datetime, decimal, fractions, statistics, calendar, warnings, types, collections.abc, weakref, builtins, errno
from decimal import Decimal as D
from fractions import Fraction as F
print(D("0.1") + D("0.2"), D(1) / D(3), D("1.10").quantize(D("0.1")), D(2).sqrt(), D("-3.5") // 2, repr(D("1E+3")), D("1.5") > 1, f"{D('1234.5'):,.2f}")
print(F(1, 3) + F(1, 6), F("0.25"), F(3, 4) ** 2, float(F(1, 8)), F(7, 2) // 1, F(0.5), max(F(1, 2), F(2, 3)))
print(statistics.mean([1, 2, 3, 4]), statistics.median([3, 1, 2]), statistics.stdev([1, 2, 3, 4]), statistics.mode("aab"), statistics.fmean([1.5, 2.5]))
d = datetime.date(2024, 2, 28) + datetime.timedelta(days=2); print(d, d.weekday(), d.isoformat(), d.strftime("%d/%m/%Y"), d - datetime.date(2024, 1, 1), repr(d))
t = datetime.datetime(2024, 5, 6, 7, 8, 9); print(t, t + datetime.timedelta(hours=20), t.isoformat(), t.strftime("%Y-%m-%d %H:%M:%S"), t.date(), t.replace(year=2000), datetime.datetime.fromisoformat("2024-01-02T03:04:05"), t > datetime.datetime(2023, 1, 1), t.replace(tzinfo=datetime.timezone.utc))
print(calendar.monthrange(2024, 2), calendar.isleap(1900)); print(calendar.month(2024, 2))
print(isinstance([], collections.abc.Sequence), isinstance({}, collections.abc.Mapping), isinstance(5, collections.abc.Iterable), isinstance(print, collections.abc.Callable), issubclass(dict, collections.abc.MutableMapping), isinstance((x for x in []), collections.abc.Iterator))
class M(collections.abc.Mapping):
    def __getitem__(s, k): return {"a": 1}[k]
    def __iter__(s): return iter(["a"])
    def __len__(s): return 1
m = M(); print(m.get("a"), m.get("z"), "a" in m, dict(m), list(m.items()), isinstance(m, collections.abc.Mapping))
n = types.SimpleNamespace(a=1); n.b = 2; print(n, isinstance(lambda: 0, types.FunctionType), builtins.len([1]), errno.ENOENT)
class O: pass
o = O(); r = weakref.ref(o); print(r() is o); o = None; print(r())
