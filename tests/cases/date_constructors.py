# The constructors of datetime and constant arithmetic: the common forms are made natively, the others by the Python code.
import datetime as D
import pickle
from datetime import date, datetime, time, timedelta, timezone


class Sub(datetime):
    pass


class Zone(D.tzinfo):
    def utcoffset(self, dt): return timedelta(hours=2)
    def tzname(self, dt): return "Z2"
    def dst(self, dt): return None


class Index:
    def __init__(self, n): self.n = n
    def __index__(self): return self.n


class Int(int):
    pass


def show(f, *a, **k):
    try:
        r = f(*a, **k)
        print(type(r).__name__, repr(r), hash(r) == hash(f(*a, **k)), pickle.loads(pickle.dumps(r)) == r)
    except Exception as e:
        print(type(e).__name__, e, e.args)


for a in ((2024, 2, 29), (2023, 2, 29), (1900, 2, 29), (2000, 2, 29), (0, 1, 1), (10000, 1, 1), (9999, 12, 31), (1, 1, 1), (2024, 13, 1), (2024, 0, 1), (2024, 4, 31), (2024, 1, 0),
          (2024, 1), (), (True, True, True), (2024.0, 1, 1), ("2024", 1, 1), (Index(2024), Index(2), Int(3)), (2**40, 1, 1), (-2**70, 1, 1), (2024, None, 1)):
    show(date, *a)
    show(datetime, *a)
    show(Sub, *a) if len(a) == 3 and a[0] == 2024 and a[1:] == (2, 29) else None
for a in ((23, 59, 59, 999999), (24,), (0, 60), (0, 0, 60), (0, 0, 0, 1000000), (-1,), (0, -1), (1,), (), (True,), (1.5,), (1, 2, 3, 4, timezone.utc), (1, 2, 3, 4, Zone()), (1, 2, 3, 4, "utc"), (1, 2, 3, 4, 5)):
    show(time, *a) if not a or not isinstance(a[-1], Zone) else print(time(*a).utcoffset())
    show(datetime, 2024, 5, 6, *a) if not a or not isinstance(a[-1], Zone) else print(datetime(2024, 5, 6, *a).isoformat())
for f in (0, 1, 2, -1, True, None, 1.0):
    show(time, 1, fold=f)
    show(datetime, 2024, 1, 1, fold=f)
    print(time(1, fold=f).fold if f in (0, 1) and type(f) is not float else "")
show(datetime, day=1, year=2024, month=3, tzinfo=None, microsecond=5)
show(date, 2024, day=3, month=3)
show(time, second=3, tzinfo=timezone(timedelta(hours=-3)))
for a in ((), (1,), (0, 1), (0, 0, 1), (-1,), (0, -1), (0, 0, -1), (1, 2, 3, 4, 5, 6, 7), (0, 86400), (0, 86399, 1000000), (999999999,), (1000000000,), (-999999999,), (-999999999, -1), (999999999, 86400), (1.5,), (0, .5), (0, 0, .5), (0, 0, 1.5), (0, 0, 2.5),
          (True,), (Int(3),), ("1",), (None,), (0, 2**62), (0, 0, 2**63 - 1), (0, 0, 0, 2**62), (0, 0, 2**80), (0, 0, 0, 0, 2**60), (0, 0, 0, 0, 0, 2**62), (0, 0, 0, 0, 0, 0, 2**62), (-2**63, 2**62, 5, 2**62)):
    show(timedelta, *a)
show(timedelta, hours=5, weeks=-1)
show(timedelta, minutes=1, milliseconds=1)
print(type(Sub(2024, 1, 2)), Sub(2024, 1, 2) == datetime(2024, 1, 2), datetime(2024, 1, 2) - timedelta(days=1), datetime(2024, 1, 2, tzinfo=Zone()).tzname())

# constants worked out beforehand
print(2**31, -2**31, -2**63, 2**64 - 1, 1 << 40, 7 // 2, -7 // 2, -7 % 3, 7 / 2, 1e300 * 10, 2**-1, 2**0.5, 0x10 | 3, 6 & 3, 6 ^ 3, ~5, +5, 60 * 60 * 24, 1.5 - 1, -0.0, 0 * -1.0, 1024 * 1024 * 1.0)
print(1e308 * 10, -1e308 * 10, 1 - True, 5 % -3, 5.5 % -2, 5.5 // 2, 1_000_000 * 1_000_000 * 1_000_000 * 1_000_000)
for f in (lambda: 1 / 0, lambda: 1 // 0, lambda: 1 % 0, lambda: 1.0 / 0, lambda: 0**-1, lambda: 1 << -1, lambda: 1.0 << 2, lambda: 1e400 - 1e400, lambda: 10.0**400, lambda: ~1.5, lambda: (-8)**(1 / 3)):
    try:
        print(f())
    except Exception as e:
        print(type(e).__name__, e)
