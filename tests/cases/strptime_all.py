"""strptime and strftime: the common formats, and what is wrong in them."""
import time
from datetime import date, datetime, timedelta, timezone


def t(f, *a):
    try:
        r = f(*a)
        print(repr(r) if not isinstance(r, time.struct_time) else tuple(r))
    except Exception as e:
        print(type(e).__name__, e)


P = datetime.strptime
CASES = [("2024-03-05 12:34:56", "%Y-%m-%d %H:%M:%S"), ("2024-02-29", "%Y-%m-%d"), ("2023-02-29", "%Y-%m-%d"), ("2024-3-5", "%Y-%m-%d"), ("2024-13-05", "%Y-%m-%d"), ("2024-03-32", "%Y-%m-%d"), ("2024-03-00", "%Y-%m-%d"),
         ("20240305T123456", "%Y%m%dT%H%M%S"), ("1231", "%H%M"), ("123", "%H%M"), ("12", "%H%M"), ("9:5", "%H:%M"), ("24:00", "%H:%M"), ("23:60", "%H:%M"), ("12:00:60", "%H:%M:%S"), ("12:00:61", "%H:%M:%S"), ("12:00:62", "%H:%M:%S"),
         ("1.5", "%S.%f"), ("1.123456", "%S.%f"), ("1.1234567", "%S.%f"), ("1.", "%S.%f"), ("68", "%y"), ("69", "%y"), ("0001-01-01", "%Y-%m-%d"), ("0000-01-01", "%Y-%m-%d"), ("999-01-01", "%Y-%m-%d"),
         ("2024-03-05 ", "%Y-%m-%d"), (" 2024-03-05", "%Y-%m-%d"), ("2024-03-05 x", "%Y-%m-%d"), ("2024-03-05   12", "%Y-%m-%d %H"), ("2024-03-05\t12", "%Y-%m-%d %H"), ("2024-03-0512", "%Y-%m-%d %H"), ("2024-03-05 12", "%Y-%m-%d   %H"),
         ("5 mar 2024", "%d %b %Y"), ("Tue Mar  5 12:00:00 2024", "%c"), ("03/05/24", "%x"), ("12:01 PM", "%I:%M %p"), ("2024 100", "%Y %j"), ("2024-03-05T12:34:56+0130", "%Y-%m-%dT%H:%M:%S%z"), ("2024-03-05T12Z", "%Y-%m-%dT%H%z"),
         ("100%", "%H0%%"), ("10%", "%H%%"), ("AT 5", "at %d"), ("29.02", "%d.%m"), ("30.02", "%d.%m"), ("2024 2024", "%Y %Y"), ("24 2024", "%y %Y"), ("5", "%Q"), ("5", "%"), ("", ""), ("a", ""), ("", "%Y"), ("\u0661\u0662", "%H"), ("1\u00a02", "%d %m"),
         ("2024-W10-2", "%G-W%V-%u"), ("2024 10 2", "%Y %U %w"), ("a.b", "a.b"), ("axb", "a.b"), ("5 5", "%d%m"), ("311", "%d%m"), ("1112", "%m%d%H"), (" 5", "%d"), ("  5", " %d")]
for s, f in CASES:
    print(s, "|", f, end=" -> ")
    t(P, s, f)
    t(time.strptime, s, f)
t(P, 5, "%Y"); t(P, "5", 5); t(time.strptime, b"5", "%d")


class Own(datetime):
    pass


t(Own.strptime, "2024-03-05", "%Y-%m-%d")
d = datetime(2024, 3, 5, 7, 8, 9, 1234)
z = d.replace(tzinfo=timezone(timedelta(hours=5, minutes=30), "XX"))
FORMATS = ["%Y-%m-%d %H:%M:%S", "%d/%m/%y", "%f", "%H%M%S.%f", "%j", "100%%", "%", "a%", "", "%z|%Z|%:z", "%a %b %A %B %p %I", "%Y\u20ac%m", "%x %X", "%e" if time.strftime("%e", (2024, 3, 5, 0, 0, 0, 0, 1, 0)) else "%d", "no directive", "%Y%%Y"]
for x in (d, z, d.date(), d.time(), Own(2024, 12, 31), datetime(987, 1, 2), date(1, 1, 1)):
    for f in FORMATS:
        if x.__class__ in (datetime, date) and x.year < 1000 and ("%Y" in f or "%y" in f or "%x" in f):
            continue        # differs between systems
        t(x.strftime, f)
    print(f"{x:%H:%M}" if not type(x) is date else f"{x:%m}")
t(d.strftime, 5)
w = timedelta(days=1, seconds=5)
print(d + w, w + d, d - w, d - d.replace(day=1), w + w, w - w, d.date() + w, z - w, z - z, z - d.replace(tzinfo=timezone.utc))
for f in (lambda: d + 1, lambda: 1 + d, lambda: d - 1, lambda: w + 1, lambda: 1 - w, lambda: d - z, lambda: datetime.max + w, lambda: timedelta.max + w, lambda: d + d, lambda: d.__add__(1), lambda: w.__sub__(d), lambda: datetime.__add__(5, w)):
    t(f)
print(type(Own(2024, 1, 1) + w).__name__, type(w + Own(2024, 1, 1)).__name__, Own(2024, 1, 2) - Own(2024, 1, 1))
