"""time.strftime: every code, and wrong arguments."""
import sys
import time


def t(*a):
    try:
        print(ascii(time.strftime(*a)))
    except Exception as e:
        print(type(e).__name__, e)


codes = "aAbBcCdDeFgGhHIjmMnprRStTuUVwWxXyY%"
for y in (2024, 2021, 2020, 1999, 2015, 2026):
    first = time.strptime(f"{y} 1 1", "%Y %m %d").tm_wday
    leap = y % 4 == 0
    for m, d, yday in ((1, 1, 1), (1, 3, 3), (1, 7, 7), (12, 29, 363 + leap), (12, 31, 365 + leap)):
        s = (y, m, d, 15 if d > 3 else 0, 4, 5, (first + yday - 1) % 7, yday, 0)
        print(s, *(ascii(time.strftime("%" + c, s)) for c in codes))
for s in ((2024, 13, 1, 0, 0, 0, 0, 1, 0), (2024, 1, 32, 0, 0, 0, 0, 1, 0), (2024, 1, 1, 24, 0, 0, 0, 1, 0), (2024, 1, 1, 0, 60, 0, 0, 1, 0), (2024, 1, 1, 0, 0, 62, 0, 1, 0), (2024, 1, 1, 0, 0, 0, -2, 1, 0),
          (2024, 1, 1, 0, 0, 0, 7, 1, 0), (2024, 1, 1, 0, 0, 0, 0, 367, 0), (2024, 0, 0, 0, 0, 0, 0, 0, 0), (2024, 1), 5, [1] * 9):
    t("%Y %m %d %a %j", s)
s = (2004, 2, 1, 5, 0, 0, 6, 32, 0)
t(5, s); t("%Y\0%m", s); t("\u20ac%Y%%\u20ac", s); t("%Od %OH %Ey %EY", s); t("", s)
if sys.platform == "win32":
    for f in ("%", "a%", "%q", "%-d", "%5d", "%#d %#H %#j %#Y %#y %#m", "%#x", "%#c", "%#", "%E", "%i", "%\u00e9", "%P"):
        t(f, s)
    t("%Y", (0, 1, 1, 0, 0, 0, 0, 1, 0)); t("%Y", (10000, 1, 1, 0, 0, 0, 0, 1, 0)); t("%y", (1800, 1, 1, 0, 0, 0, 0, 1, 0)); t("%Y %C %F %G", (987, 1, 1, 0, 0, 0, 0, 1, 0))
else:
    for f in ("%-d", "%5d", "%_H", "%^a", "%P", "%k", "%q", "a%", "%s" * 0, "%010Y"):
        t(f, s)
print(time.asctime(s), len(time.strftime("%Z")) > 0, time.strftime("%Y") == str(time.localtime().tm_year))
