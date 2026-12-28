# Comparisons of dates, times and spans: every pair, and other types.
from datetime import date, datetime, time, timedelta, timezone
import operator
class D(datetime): pass
class E(date): pass
class Odd:
    def __eq__(s, o): return "eq"
    def __lt__(s, o): return "lt"
    def __gt__(s, o): return "gt"
u, v = timezone.utc, timezone(timedelta(hours=2))
a = datetime(2024, 1, 2, 3, 4, 5, 6)
xs = [a, a.replace(fold=1), a.replace(microsecond=7), a.replace(year=1), D(2024, 1, 2, 3, 4, 5, 6), a.replace(tzinfo=u), a.replace(tzinfo=v), a.replace(tzinfo=u, hour=1), date(2024, 1, 2), E(2024, 1, 2), date(2023, 12, 31),
      timedelta(1), timedelta(1, 2), timedelta(-1, 5, 7), timedelta(hours=24), time(1, 2), time(1, 2, tzinfo=u), 5, None, Odd(), datetime.max, datetime.min]
for op in (operator.lt, operator.le, operator.gt, operator.ge, operator.eq, operator.ne):
    out = []
    for x in xs:
        for y in xs:
            try: r = op(x, y)
            except TypeError as e: r = str(e)
            out.append({True: "1", False: "0"}.get(r, r))
    short = [o for o in out if len(o) > 1]
    print(op.__name__, "".join(o if len(o) == 1 else "x" for o in out), len(short), sorted(set(short)))
print(sorted(xs[:5]) == [xs[3], xs[0], xs[1], xs[4], xs[2]], max(xs[:4]), min(xs[8:11]), sorted(xs[11:15]), len({a, a.replace(), D(2024, 1, 2, 3, 4, 5, 6)}), a.__lt__(5), datetime.__lt__(a, a), date.__eq__(date(1, 1, 1), 3), datetime.__lt__.__name__, xs[8] in xs, xs.index(timedelta(hours=24)))
