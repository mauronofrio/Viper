from datetime import *
import random
r = random.Random(2); u = timezone(timedelta(hours=-3, minutes=-30))
class D(datetime):
    def isoformat(s, *a, **k): return "D" + super().isoformat(*a, **k)
class S(datetime): pass
for x in (datetime(1, 2, 3), datetime(2024, 12, 31, 23, 59, 59, 999999), datetime(987, 1, 1, 0, 0, 0, 5), datetime(2024, 1, 1, tzinfo=u), D(2020, 1, 2, 3), S(2020, 1, 2, 3), date(5, 6, 7), date(2024, 10, 11), datetime(2024, 1, 1, 5, fold=1)):
    print(x, x.isoformat(), str(x), f"{x}", repr(x), "%s" % x)
    if isinstance(x, datetime): print(x.isoformat(" "), x.isoformat(sep="_"), x.isoformat("T", "minutes"), x.isoformat(timespec="milliseconds"))
for f in (lambda: datetime.isoformat(5), lambda: date(1, 1, 1).isoformat(1), lambda: datetime(1, 1, 1).isoformat("ab"), lambda: datetime(1, 1, 1).isoformat(timespec="x")):
    try: print(f())
    except Exception as e: print(type(e).__name__)
for _ in range(200):
    x = datetime(1, 1, 1) + timedelta(days=r.randrange(3652058), seconds=r.randrange(86400), microseconds=r.choice([0, r.randrange(10**6)])); assert datetime.fromisoformat(x.isoformat()) == x and x.date().isoformat() == x.isoformat()[:10] and str(x) == x.isoformat(" "); print(x, end=" ")
print(datetime.isoformat(datetime(2020, 1, 1)), date.isoformat(datetime(2020, 1, 1, 5)), list(map(str, [date(2020, 1, 1)])))
