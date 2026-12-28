from _time import time, time_ns, monotonic, perf_counter, perf_counter_ns, process_time, thread_time, sleep, timezone, altzone, daylight, tzname
import _structseq
import _time


def monotonic_ns(): return int(monotonic() * 1_000_000_000)
def process_time_ns(): return int(process_time() * 1_000_000_000)
def thread_time_ns(): return int(thread_time() * 1_000_000_000)


_STRUCT_TM_ITEMS = 11


struct_time = _structseq.make("struct_time", "time", "tm_year tm_mon tm_mday tm_hour tm_min tm_sec tm_wday tm_yday tm_isdst", "tm_zone tm_gmtoff")


def localtime(secs=None):
    return struct_time(_time.localtime(time() if secs is None else secs))


def gmtime(secs=None):
    return struct_time(_time.gmtime(time() if secs is None else secs))


def mktime(t):
    return _time.mktime(tuple(t))


def strftime(fmt, t=None):
    return _time.strftime(fmt, tuple(localtime() if t is None else t))


def asctime(t=None):
    t = localtime() if t is None else t
    return (f"{('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[t[6]]} "
            f"{('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')[t[1] - 1]} "
            f"{t[2]:2} {t[3]:02}:{t[4]:02}:{t[5]:02} {t[0]}")


def ctime(secs=None):
    return asctime(localtime(secs))


def strptime(s, fmt="%a %b %d %H:%M:%S %Y"):
    import _strptime
    return _strptime._strptime_time(s, fmt)


def thread_time():
    return process_time()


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
