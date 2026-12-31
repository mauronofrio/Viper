"""Dates, times and durations as text or numbers: the rules of the crate speedate, and the time zone with a fixed offset."""
from datetime import date, datetime, time, timedelta, tzinfo
from math import floor

try:
    from _accel import iso_quick
except ImportError:                                # in CPython, for the tests
    iso_quick = None

SECONDS, MILLISECONDS, INFER = 1, 2, 0
WATERSHED = 20_000_000_000


class ParseError(Exception):
    pass


TOO_SHORT = "input is too short"
EXTRA = "unexpected extra characters at the end of the input"
YEAR_0 = "year 0 is out of range"
TIME_LARGE = "numeric times may not exceed 86,399 seconds"
FRACTION_LONG = "second fraction value is more than 6 digits long"
DUR_LARGE = "a numeric value in the duration is too large"
DUR_DAYS = "durations may not exceed 999,999,999 days"
DUR_HOURS = "durations may not exceed 999,999,999 hours"
DUR_BAD_DAYS = '"day" identifier in duration not correctly formatted'
U32 = 0xFFFFFFFF
I64_MAX = 0x7FFFFFFFFFFFFFFF


def half_away(x):
    """round() as in Rust, for numbers not below zero."""
    r = floor(x)
    return r + 1 if x - r >= 0.5 else r


class TzInfo(tzinfo):
    __module__ = "pydantic_core._pydantic_core"
    __slots__ = ("_seconds",)

    def __new__(cls, seconds=0.0):
        return tz_of(int(seconds))

    def __init__(self, seconds=0.0):
        pass

    def utcoffset(self, dt, /):
        return timedelta(0, self._seconds)

    def tzname(self, dt, /):
        return str(self)

    def dst(self, dt, /):
        return None

    def fromutc(self, dt, /):
        return dt + timedelta(0, self._seconds)

    def __repr__(self):
        return f"TzInfo({self._seconds})"

    def __str__(self):
        s = self._seconds
        if s == 0:
            return "UTC"
        a = abs(s)
        r = f"{'+' if s >= 0 else '-'}{a // 3600:02}:{a // 60 % 60:02}"
        return f"{r}:{a % 60:02}" if a % 60 else r

    def __hash__(self):
        return hash(self._seconds)

    def _other(self, other):
        if isinstance(other, tzinfo):
            d = other.utcoffset(None)
            if d is not None:
                t = d.total_seconds()
                return half_away(t) if t >= 0 else -half_away(-t)
        return None

    def __eq__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds == o

    def __ne__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds != o

    def __lt__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds < o

    def __le__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds <= o

    def __gt__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds > o

    def __ge__(self, other):
        o = self._other(other)
        return NotImplemented if o is None else self._seconds >= o

    def __deepcopy__(self, _memo, /):
        return tz_of(self._seconds)

    def __reduce__(self):
        return (TzInfo, (self._seconds,))


def _make_tz(seconds):
    z = tzinfo.__new__(TzInfo)
    z._seconds = seconds
    return z


UTC = _make_tz(0)


def tz_of(seconds):
    if seconds == 0:
        return UTC
    if abs(seconds) >= 86400:
        raise ValueError(f"TzInfo offset must be strictly between -86400 and 86400 (24 hours) seconds, got {seconds}")
    return _make_tz(seconds)


# --- numbers in text ---

def int_of(b):
    """The whole number of the bytes, None if it isn't one that fits 64 bits."""
    if not b:
        return None
    d = b[1:] if len(b) > 1 and b[0] in b"+-" else b
    if not d.isdigit():
        return None
    n = int(d)
    if b[0] == 45:
        n = -n
    return n if -I64_MAX - 1 <= n <= I64_MAX else None


def number_of(b):
    """int, float or None: a float only for text with a point where the digits end."""
    n = int_of(b)
    if n is not None:
        return n
    if b"." not in b:
        return None
    s = b[1:] if len(b) > 1 and b[0] in b"+-" else b
    whole, _, rest = s.partition(b".")
    if whole and not whole.isdigit():
        return None
    e = rest.lower().find(b"e")
    if e >= 0:
        x = rest[e + 1:]
        if x[:1] in (b"+", b"-"):
            x = x[1:]
        if not x.isdigit():
            return None
        rest = rest[:e]
    if rest and not rest.isdigit() or not whole and not rest:
        return None
    return float(b)


# --- dates ---

_month_days = (0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _two(b, i, what):
    if i + 1 >= len(b) or not 48 <= b[i] <= 57 or not 48 <= b[i + 1] <= 57:
        raise ParseError(what)
    return b[i] * 10 + b[i + 1] - 528


def _ymd(b):
    if len(b) < 10:
        raise ParseError(TOO_SHORT)
    y = _two(b, 0, "invalid character in year") * 100 + _two(b, 2, "invalid character in year")
    if b[4] != 45:
        raise ParseError("invalid date separator, expected `-`")
    m = _two(b, 5, "invalid character in month")
    if b[7] != 45:
        raise ParseError("invalid date separator, expected `-`")
    d = _two(b, 8, "invalid character in day")
    if not 1 <= m <= 12:
        raise ParseError("month value is outside expected range of 1-12")
    if d < 1 or d > (29 if m == 2 and _leap(y) else _month_days[m]):
        raise ParseError("day value is outside expected range")
    return y, m, d


def _split_unit(t, unit):
    """Seconds and microseconds of a timestamp."""
    if unit == INFER:
        if t == -I64_MAX - 1:
            raise ParseError("dates before 0000 are not supported as unix timestamps")
        unit = SECONDS if abs(t) <= WATERSHED else MILLISECONDS
    if unit == SECONDS:
        return t, 0
    s, ms = divmod(t, 1000)
    return s, ms * 1000


_epoch = date(1970, 1, 1).toordinal()


def _day_of(seconds):
    """The date and the second in the day."""
    if seconds < -62_167_219_200:
        raise ParseError("dates before 0000 are not supported as unix timestamps")
    if seconds > 253_402_300_799:
        raise ParseError("dates after 9999 are not supported as unix timestamps")
    days, s = divmod(seconds, 86400)
    n = days + _epoch
    if n < 1:
        raise ParseError(YEAR_0)
    return date.fromordinal(n), s


def parse_date(b, unit):
    if iso_quick is not None and (q := iso_quick(b, 1)) is not None:
        return date(*q)
    try:
        y, m, d = _ymd(b)
        if len(b) > 10:
            raise ParseError(EXTRA)
    except ParseError:
        n = int_of(b)
        if n is None:
            raise
        s, us = _split_unit(n, unit)
        r, left = _day_of(s)
        if left or us:
            raise ParseError("Timestamp is not an exact date")
        return r
    if y == 0:
        raise ParseError(YEAR_0)
    return date(y, m, d)


# --- times ---

def _clock(b, at, cut):
    """hour, minute, second, microsecond and where they end."""
    n = len(b)
    if n - at < 5:
        raise ParseError(TOO_SHORT)
    h = _two(b, at, "invalid character in hour")
    if b[at + 2] != 58:
        raise ParseError("invalid time separator, expected `:`")
    m = _two(b, at + 3, "invalid character in minute")
    if h > 23:
        raise ParseError("hour value is outside expected range of 0-23")
    if m > 59:
        raise ParseError("minute value is outside expected range of 0-59")
    p = at + 5
    if p >= n or b[p] != 58:
        return h, m, 0, 0, p
    s = _two(b, p + 1, "invalid character in second")
    if s > 59:
        raise ParseError("second value is outside expected range of 0-59")
    p += 3
    us = 0
    if p < n and (b[p] == 46 or b[p] == 44):
        p += 1
        i = 0
        while p < n and 48 <= b[p] <= 57:
            if i < 6:
                us = us * 10 + b[p] - 48
            elif not cut:
                raise ParseError(FRACTION_LONG)
            i += 1
            p += 1
        if i == 0:
            raise ParseError("second fraction digits missing after `.`")
        if i < 6:
            us *= 10 ** (6 - i)
    return h, m, s, us, p


def _zone(b, p):
    """The offset in seconds of what follows the time, None without one."""
    n = len(b)
    if p >= n:
        return None
    c = b[p]
    p += 1
    if c == 90 or c == 122:
        off = 0
    else:
        if c == 43:
            sign = 1
        elif c == 45:
            sign = -1
        elif c == 226 and b[p:p + 2] == b"\x88\x92":
            sign = -1
            p += 2
        else:
            raise ParseError("invalid timezone sign")
        h = _two(b, p, "invalid timezone hour")
        p += 2
        if p < n and b[p] == 58:
            p += 1
        m = _two(b, p, "invalid timezone minute")
        if m >= 60:
            raise ParseError("timezone minute value is outside expected range of 0-59")
        off = sign * (h * 3600 + m * 60)
        if abs(off) >= 86400:
            raise ParseError("timezone offset must be less than 24 hours")
        p += 2
    if n > p:
        raise ParseError(EXTRA)
    return off


def parse_time(b, cut):
    if iso_quick is not None and (q := iso_quick(b, 2)) is not None:
        h, m, s, us, off = q
        return time(h, m, s, us, None if off is None else tz_of(off))
    h, m, s, us, p = _clock(b, 0, cut)
    off = _zone(b, p)
    return time(h, m, s, us, None if off is None else tz_of(off))


def time_from(seconds, us):
    if seconds < 0:
        raise ParseError("time in seconds should be positive")
    if us >= 1_000_000:
        seconds += us // 1_000_000
        us %= 1_000_000
    if seconds >= 86400:
        raise ParseError(TIME_LARGE)
    return time(seconds // 3600, seconds // 60 % 60, seconds % 60, us, UTC)


def _i64(x):
    """A float cut as Rust does: no more than 64 bits."""
    return I64_MAX if x >= 9.2e18 else -I64_MAX - 1 if x <= -9.2e18 else floor(x)


def time_from_float(x):
    if x != x:
        raise ParseError("NaN values not permitted")
    return time_from(_i64(x), half_away(abs(x - int(x)) * 1e6) if abs(x) < 1e18 else 0)


# --- date and time ---

def datetime_from(t, us, unit):
    s, more = _split_unit(t, unit)
    us += more
    if us >= 1_000_000:
        s += us // 1_000_000
        us %= 1_000_000
    d, s = _day_of(s)
    return datetime(d.year, d.month, d.day, s // 3600, s // 60 % 60, s % 60, us, UTC)


def _float_unit(x, unit):
    return unit if unit != INFER else MILLISECONDS if abs(x) > WATERSHED else SECONDS


def datetime_from_float(x, unit):
    if x != x:
        raise ParseError("NaN values not permitted")
    unit = _float_unit(x, unit)
    f = x - floor(x) if abs(x) < 1e18 else 0.0
    return datetime_from(_i64(x), half_away(f * (1000.0 if unit == MILLISECONDS else 1e6)), unit)


def parse_datetime(b, cut, unit):
    if iso_quick is not None and (q := iso_quick(b, 0)) is not None:
        y, mo, d, h, m, s, us, off = q
        return datetime(y, mo, d, h, m, s, us, None if off is None else tz_of(off))
    try:
        y, mo, d = _ymd(b)
        if len(b) < 11 or b[10] not in b"Tt _":
            raise ParseError("invalid datetime separator, expected `T`, `t`, `_` or space")
        h, m, s, us, p = _clock(b, 11, cut)
        off = _zone(b, p)
    except ParseError:
        n = number_of(b)
        if n is None:
            raise
        if type(n) is int:
            return datetime_from(n, 0, unit)
        if not cut:
            unit = _float_unit(n, unit)
            digits = len(b.partition(b".")[2])
            if unit == MILLISECONDS and digits > 3:
                raise ParseError("millisecond fraction value is more than 3 digits long")
            if unit == SECONDS and digits > 6:
                raise ParseError(FRACTION_LONG)
        return datetime_from_float(n, unit)
    if y == 0:
        raise ParseError(YEAR_0)
    return datetime(y, mo, d, h, m, s, us, None if off is None else tz_of(off))


# --- durations ---

def _duration(positive, days, seconds, us):
    if us >= 1_000_000:
        seconds += us // 1_000_000
        us %= 1_000_000
        if seconds > U32:
            raise ParseError(DUR_LARGE)
    if seconds >= 86400:
        days += seconds // 86400
        seconds %= 86400
        if days > U32:
            raise ParseError(DUR_LARGE)
    if days > 999_999_999:
        raise ParseError(DUR_DAYS)
    return timedelta(days, seconds, us) if positive else timedelta(-days, -seconds, -us)


def duration_from(n):
    a = abs(n)
    if a // 86400 > U32:
        raise ParseError(DUR_DAYS)
    return _duration(n >= 0, a // 86400, a % 86400, 0)


def duration_from_float(x):
    if x != x:
        raise ParseError("NaN values not permitted")
    a = abs(x)
    if a / 86400.0 >= U32:
        raise ParseError(DUR_DAYS)
    whole = floor(a)
    return _duration(x >= 0, int(a / 86400.0), whole % 86400, half_away((a - whole) * 1e6))


def _digits(b, p):
    e = p
    n = len(b)
    while e < n and 48 <= b[e] <= 57:
        e += 1
    if e == p:
        raise ParseError("invalid digit in duration")
    v = int(b[p:e])
    if v > U32:
        raise ParseError(DUR_LARGE)
    return v, e


_time_units = {72: 3600, 77: 60, 83: 1}
_date_units = {89: 365, 77: 30, 87: 7, 68: 1}


def _within(n):
    if n > U32:
        raise ParseError(DUR_LARGE)
    return n


def _iso_duration(b, p):
    start = p
    n = len(b)
    in_time = had_fraction = False
    day = second = us = 0
    while p < n:
        if b[p] == 84:
            if in_time:
                raise ParseError("`t` character repeated in duration")
            in_time = True
            p += 1
            continue
        v, p = _digits(b, p)
        f = None
        if p < n and (b[p] == 46 or b[p] == 44):
            dec, den = 0.0, 1.0
            p += 1
            while p < n and 48 <= b[p] <= 57:
                dec = dec * 10.0 + (b[p] - 48)
                den *= 10.0
                p += 1
            f = dec / den
        if had_fraction:
            raise ParseError("quantity fraction invalid in duration")
        if f is not None:
            had_fraction = True
        mult = (_time_units if in_time else _date_units).get(b[p] if p < n else 0)
        if mult is None:
            raise ParseError("quantity invalid in time part of duration" if in_time else "quantity invalid in date part of duration")
        p += 1
        if in_time:
            second = _within(second + _within(mult * v))
            if f is not None:
                extra = f * mult
                whole = int(extra)
                second = _within(second + whole)
                us = _within(us + half_away((extra - whole) * 1e6))
        else:
            day = _within(day + _within(v * mult))
            if f is not None:
                extra = f * mult
                whole = int(extra)
                day = _within(day + whole)
                extra = (extra - whole) * 86400.0
                whole = int(extra)
                second = _within(second + whole)
                us += half_away((extra - whole) * 1e6)
    if p - start < 2:
        raise ParseError(TOO_SHORT)
    return day, second, us


def _long_time(b, cut):
    """hours:minutes[:seconds], with as many hours as one likes."""
    if len(b) < 5:
        raise ParseError(TOO_SHORT)
    hours, sep, rest = b.partition(b":")
    if not sep:
        raise ParseError("invalid character in hour")
    if len(hours) > 10:
        raise ParseError(DUR_HOURS)
    if hours and not hours.isdigit():
        raise ParseError("invalid character in hour")
    h = int(hours) if hours else 0
    if h > 2_400_000_000:
        raise ParseError(DUR_HOURS)
    if len(rest) > 12:
        if not cut:
            raise ParseError(FRACTION_LONG)
        rest = rest[:12]
    b = b"00:" + rest
    _, m, s, us, p = _clock(b, 0, cut)
    if len(b) > p:
        raise ParseError(EXTRA)
    return h // 24, h % 24 * 3600 + m * 60 + s, us


def parse_duration(b, cut):
    positive = True
    if b[:1] == b"-":
        positive = False
        b = b[1:]
    elif b[:1] == b"+":
        b = b[1:]
    if not b:
        raise ParseError(TOO_SHORT)
    if b[0] == 80:
        day, second, us = _iso_duration(b, 1)
    elif len(b) < 5 or b"d" in b or b"D" in b:
        day, p = _digits(b, 0)
        if b[p:p + 1] == b" ":
            p += 1
        if b[p:p + 1] not in (b"d", b"D"):
            raise ParseError(DUR_BAD_DAYS)
        rest = b[p + 1:]
        for w in (b"ays", b"ay", b"AYS", b"AY"):
            if rest.startswith(w):
                rest = rest[len(w):]
                break
        else:
            if rest[:1] in (b"a", b"A"):
                raise ParseError(DUR_BAD_DAYS)
        for w in (b", ", b",", b" "):
            if rest.startswith(w):
                rest = rest[len(w):]
                break
        second = us = 0
        if rest:
            more, second, us = _long_time(rest, cut)
            if more > 0:
                raise ParseError(DUR_HOURS)
    else:
        day, second, us = _long_time(b, cut)
    return _duration(positive, day, second, us)


# --- text of the limits, as speedate writes them ---

def offset_of(t, dt=None):
    """The offset in seconds of a time or datetime, None if it has none."""
    z = t.tzinfo
    if z is None:
        return None
    d = z.utcoffset(dt)
    if d is None:
        return None
    s = d.total_seconds()
    return half_away(s) if s >= 0 else -half_away(-s)


def date_text(d):
    return f"{d.year:04}-{d.month:02}-{d.day:02}"


def time_text(t, off):
    r = f"{t.hour:02}:{t.minute:02}:{t.second:02}"
    if t.microsecond:
        r = f"{r}.{t.microsecond:06}"
    if off is None:
        return r
    if off == 0:
        return r + "Z"
    a = abs(off) // 60
    return f"{r}{'-' if off < 0 else '+'}{a // 60:02}:{a % 60:02}"


def duration_text(d):
    """ISO 8601, with years of 365 days."""
    neg = d.days < 0
    if neg:
        d = -d
    days, s, us = d.days, d.seconds, d.microseconds
    r = "-P" if neg else "P"
    if days >= 365:
        r += f"{days // 365}Y"
    if days % 365:
        r += f"{days % 365}D"
    if s or us:
        r += "T"
        if s >= 3600:
            r += f"{s // 3600}H"
        if s // 60 % 60:
            r += f"{s // 60 % 60}M"
        if s % 60 or us:
            r += str(s % 60)
            if us:
                r += "." + f"{us:06}".rstrip("0")
            r += "S"
    elif not days:
        r += "T0S"
    return r
