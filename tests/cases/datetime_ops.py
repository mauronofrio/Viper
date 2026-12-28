import datetime, random, zlib
from datetime import datetime as D, timedelta as T, timezone, date

r = random.Random(3)


def attempt(f):
    try:
        return repr(f())
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def moment():
    return D(r.choice([1, 1970, 1999, 2000, 2024, 9999, r.randrange(1, 10000)]), r.randrange(1, 13), r.randrange(1, 29), r.randrange(24), r.randrange(60), r.randrange(60), r.choice([0, 999999, r.randrange(10**6)]),
             tzinfo=r.choice([None, None, None, timezone.utc, timezone(T(hours=5, minutes=30))]), fold=r.randrange(2))


def length():
    return T(r.choice([0, 1, -1, 365, r.randrange(-4000000, 4000000), 999999990]), r.randrange(-90000, 90000), r.randrange(-10**6, 10**6))


out = []
for _ in range(3000):
    a, b, x, y = moment(), moment(), length(), length()
    for f in (lambda: a + x, lambda: a - x, lambda: x + a, lambda: a - b, lambda: x + y, lambda: x - y, lambda: -x, lambda: (a + x).fold, lambda: a < b, lambda: a == b, lambda: x < y, lambda: x.total_seconds(), lambda: x * 3, lambda: x // 7):
        out.append(attempt(f))
print(len(out), zlib.crc32("\n".join(out).encode()))
print("\n".join(out[::1700]))

local = []
for t in [0, 86399, 86400, 951782400, 951868800.5, 1711846799, 1711846800, 1711850400.25, 1729990800, 1729994400, 1729998000, 2**31, -1, 1e20, float("nan"), 0.9999999, 1e9 + 0.0000005] + [r.randrange(86400 * 2, 2 * 10**9) + r.random() for _ in range(2000)]:
    local.append(attempt(lambda: (d := D.fromtimestamp(t), d.fold, d.timestamp(), date.fromtimestamp(t))))
    local.append(attempt(lambda: D.fromtimestamp(t, timezone.utc)))
for h in range(0, 48):                         # around the change of hour, both folds
    for fold in (0, 1):
        for start in (D(2024, 3, 30, 12, fold=fold), D(2024, 10, 26, 12, fold=fold)):
            local.append(attempt(lambda: (start + T(minutes=30 * h)).replace(fold=fold).timestamp()))
print(zlib.crc32("\n".join(local).encode()), local[:36:3])

for s in ("2024-01-02", "2024-01-02T03:04", "2024-01-02 03:04:05", "2024-01-02T03:04:05.123456", "2024-01-02T03:04:05.123", "2024-01-02T03:04:05.1234567", "2024-01-02T03:04:05Z", "2024-01-02T03:04:05+02:00", "20240102T030405",
          "2024-W01-2", "2024-13-02", "2024-02-30", "2024-01-02T24:00", "2024-01-02T25:00", "2024-01-02T03:60", "2024-1-2", "", "2024-01-02T", "2023-02-29", "2024-02-29", "0000-01-01", "2024-01-02T03", "2024-01-02x03:04:05,5"):
    print(s, attempt(lambda: D.fromisoformat(s)))


class Mine(D):
    pass


m = Mine(2024, 1, 1)
print(type(m + T(1)).__name__, type(m - T(1)).__name__, type(Mine.fromisoformat("2024-01-01T10:00:00")).__name__, type(Mine.fromtimestamp(10**9)).__name__, type(Mine.now()).__name__, m - D(2023, 1, 1))
now = D.now()
print(type(now).__name__, abs((D.now() - now).total_seconds()) < 5, now.tzinfo, D.now(timezone.utc).tzinfo, {D(2024, 1, 1) + T(1): 1}[D(2024, 1, 2)], hash(T(1) + T(2)) == hash(T(3)))
