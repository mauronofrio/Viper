from _time import time, time_ns, monotonic, perf_counter, perf_counter_ns, process_time, thread_time, sleep, timezone, altzone, daylight, tzname
import _structseq
import _time


def process_time_ns(): return int(process_time() * 1_000_000_000)
def thread_time_ns(): return int(thread_time() * 1_000_000_000)


_STRUCT_TM_ITEMS = 11


struct_time = _structseq.make("struct_time", "time", "tm_year tm_mon tm_mday tm_hour tm_min tm_sec tm_wday tm_yday tm_isdst", "tm_zone tm_gmtoff")


def localtime(secs=None, /):
    return _structseq.fast(struct_time, _time.localtime(time() if secs is None else secs), 9)


def gmtime(secs=None, /):
    return _structseq.fast(struct_time, _time.gmtime(time() if secs is None else secs), 9)


def mktime(t, /):
    return _time.mktime(t)


_NOW = object()


def strftime(fmt, t=_NOW, /):
    return _time.strftime(fmt, localtime() if t is _NOW else t)


def asctime(t=_NOW, /):
    return _time.asctime(localtime() if t is _NOW else t)


def ctime(secs=None, /):
    return asctime(localtime(secs))


def strptime(s, fmt="%a %b %d %H:%M:%S %Y"):
    import _strptime
    return _strptime._strptime_time(s, fmt)


def monotonic_ns():
    return perf_counter_ns()


def get_clock_info(name, /):
    from types import SimpleNamespace
    clocks = {"monotonic": (True, False, 1e-07), "perf_counter": (True, False, 1e-07), "time": (False, True, 1e-07),
              "process_time": (True, False, 1e-07), "thread_time": (True, False, 1e-07)}
    if name not in clocks:
        raise ValueError("unknown clock")
    mono, adjust, res = clocks[name]
    return SimpleNamespace(implementation=name, monotonic=mono, adjustable=adjust, resolution=res)
