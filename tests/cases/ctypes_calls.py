import sys
if sys.platform != "win32":
    print("only Windows"); raise SystemExit
import ctypes, threading, os
from ctypes import *
from ctypes import wintypes as w


def attempt(f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:
        return type(e).__name__, str(e)


crt, k32, u32 = cdll.msvcrt, WinDLL("kernel32", use_last_error=True), windll.user32
print(crt.abs(-5), crt.strlen(b"hello"), crt.wcslen("wide"), crt.atoi(b"42"), k32.GetCurrentProcessId() == os.getpid())
crt.pow.restype = c_double; crt.pow.argtypes = [c_double, c_double]; print(crt.pow(2, 10), crt.pow(2.5, c_double(2)), attempt(crt.pow, "x", 2), attempt(crt.pow, 1))
crt.strchr.restype = c_char_p; crt.strchr.argtypes = c_char_p, c_char; print(crt.strchr(b"abcdef", b"d"), crt.strchr(b"abc", b"z"), attempt(crt.strchr, "abc", b"b"))
b = create_string_buffer(80); print(crt.sprintf(b, b"%d %s %.2f %c|%lld", 7, b"str", c_double(1.5), 65, c_longlong(2**40)), b.value)
print(crt.sprintf(b, b"%d %d %d %d %d %.1f %.1f %d", 1, 2, 3, 4, 5, c_double(6), c_double(7), 8), b.value, crt.sscanf(b"12 abc 2.5", b"%d %s %f", byref(i := c_int()), b, byref(f := c_float())), i.value, b.value, f.value)
print(attempt(crt.abs, 1.5), attempt(crt.abs, [1]), attempt(lambda: crt.no_such_function), attempt(CDLL, "no_such_library.dll")[0], attempt(crt.abs, 2**40), attempt(lambda: k32[60000]))
CMP = CFUNCTYPE(c_int, POINTER(c_int), POINTER(c_int)); seen = []


def compare(x, y):
    seen.append(type(x).__name__); return x[0] - y[0]


arr = (c_int * 8)(5, 1, 7, 33, 99, 2, -4, 0); crt.qsort(arr, len(arr), sizeof(c_int), CMP(compare)); print(list(arr), set(seen))
F = CFUNCTYPE(c_double, c_int, c_double, c_longlong, c_float, c_char_p, c_bool, c_short); g = F(lambda *a: print(a) or a[0] + a[1] + a[3]); print(g(1, 2.5, -3, 0.5, b"five", True, -6), attempt(g, 1, 2), attempt(F, 3.5))


class PT(Structure): _fields_ = [("x", c_long), ("y", c_long)]
class R3(Structure): _fields_ = [("a", c_longlong), ("b", c_double), ("c", c_int)]


S1 = CFUNCTYPE(None, PT, R3, POINTER(PT))


@S1
def show(p, r, q): print(p.x, p.y, r.a, r.b, r.c, q.contents.x, q[0].y); q[0].x = 55


pt = PT(3, 4); print(show(pt, R3(1, 2.5, 3), byref(pt)), pt.x)


class Div(Structure): _fields_ = [("quot", c_int), ("rem", c_int)]


crt.div.restype = Div; r = crt.div(17, 5); print(r.quot, r.rem)


@WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
def each(h, l): wins.append((type(h), l)); return len(wins) < 3


wins = []; u32.EnumWindows(each, 123); print(len(wins) <= 3, set(wins))
k32.CreateFileW.restype = w.HANDLE; h = k32.CreateFileW("Z:\\no\\such\\file", 0, 0, None, 3, 0, None); print(h == w.HANDLE(-1).value, get_last_error(), set_last_error(5), get_last_error(), type(WinError(2)).__name__, WinError(5).winerror, FormatError(2) == str(WinError(2).strerror))
k32.GetModuleHandleW.restype = w.HMODULE; k32.GetModuleHandleW.argtypes = [w.LPCWSTR]; hm = k32.GetModuleHandleW("kernel32.dll"); print(hm == k32._handle, hm > 2**31)
n = w.DWORD(256); name = create_unicode_buffer(256); print(bool(k32.GetComputerNameW(name, byref(n))), len(name.value) == n.value, name.value == os.environ["COMPUTERNAME"])
k32.SetLastError(77); print(ctypes.get_last_error())


def check(res, func, args):
    if not res: raise WinError(get_last_error())
    return res


k32.GetFileAttributesW.errcheck = check; k32.GetFileAttributesW.argtypes = [w.LPCWSTR]; print(bool(k32.GetFileAttributesW("C:\\")), k32.GetFileAttributesW.errcheck is check)
print(attempt(string_at, 0), attempt(string_at, 16)[0], attempt(lambda: c_int.from_address(8).value)[0] if False else "")
proto = WINFUNCTYPE(w.BOOL, w.HWND, POINTER(w.RECT)); gw = proto(("GetWindowRect", u32), ((1, "hwnd"), (2, "rect"))); rc = gw(u32.GetDesktopWindow()); print(type(rc).__name__, rc.right > 0, type(gw(hwnd=u32.GetDesktopWindow())).__name__)
crt.toupper.restype = lambda v: chr(v); print(crt.toupper(ord("q"))); print(attempt(setattr, crt.toupper, "restype", 5), attempt(setattr, crt.toupper, "argtypes", [int]))


class Obj: _as_parameter_ = -9


print(crt.abs(Obj()), crt.abs(c_int(-3)), crt.labs(c_long(-8)), c_int.in_dll(crt, "_fmode").value, attempt(c_int.in_dll, crt, "nothing"), crt._name, crt.abs.__name__)
out = []
CB = CFUNCTYPE(None, c_int); cb = CB(out.append); ts = [threading.Thread(target=cb, args=(k,)) for k in range(5)]; [t.start() for t in ts]; [t.join() for t in ts]; print(sorted(out))
START = WINFUNCTYPE(w.DWORD, c_void_p)


@START
def native(arg): out.append(threading.get_ident() != main); return 9


main = threading.get_ident(); k32.CreateThread.restype = w.HANDLE; th = k32.CreateThread(None, 0, native, None, 0, None)
k32.WaitForSingleObject(w.HANDLE(th), 5000); code = w.DWORD(); k32.GetExitCodeThread(w.HANDLE(th), byref(code)); print(out[-1], code.value)
ole = oledll.ole32; print(attempt(ole.CLSIDFromString, "nonsense", create_string_buffer(16))[0], ole.CoInitialize(None) in (0, 1))
print(CFUNCTYPE(c_int)(lambda: CFUNCTYPE(c_int, c_int)(lambda v: v + 1)(41))(), cast(CB(print), c_void_p).value > 0)
print(repr(FormatError(6)), repr(FormatError(99999)), repr(WinError(6)), repr(FormatError(317)))
