"""How much memory objects take: not much more than in CPython (the limits leave some room)."""
import ctypes
import sys

if sys.platform == "win32":
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [(f"f{i}", ctypes.c_size_t) for i in range(9)]

    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]

    def used():
        c = Counters()
        c.cb = ctypes.sizeof(Counters)
        psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.f7
else:
    def used():
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * 4096


class Point:
    def __init__(self, a, b):
        self.a = a
        self.b = b


class Slots:
    __slots__ = ("a", "b")

    def __init__(self, a, b):
        self.a = a
        self.b = b


N = 100000
kept = []
x = "x"


def check(name, limit, make):
    keep = [None] * N
    kept.append(keep)
    before = used()
    for i in range(N):
        keep[i] = make(i)
    each = (used() - before) / N
    if name:
        print(name, "ok" if each < limit else f"{each:.0f} bytes, more than {limit}")


check("", 0, lambda i: object())           # the first time, what the program itself touches would be counted too
check("object", 115, lambda i: object())
check("two attributes", 165, lambda i: Point(x, x))
check("two slots", 165, lambda i: Slots(x, x))
check("str", 95, lambda i: "%08d" % i)
check("tuple", 90, lambda i: (x, x))
check("empty dict", 110, lambda i: {})
check("dict of 3", 270, lambda i: {"a": x, "b": x, "c": x})
check("dict of 10", 530, lambda i: dict.fromkeys(range(10)))
