"""What Viper has of pywin32; for test_packages.py."""
import ctypes, os, sys, msvcrt
import pywintypes, win32api, win32con, win32job

def t(f, *a):
    try:
        r = f(*a)
    except Exception as e:
        r = type(e).__name__, e.args[:2], len(e.args), getattr(e, "winerror", None), getattr(e, "funcname", None), e.args[-1] == getattr(e, "strerror", None)
    print(getattr(f, "__name__", ""), r if not isinstance(r, type(win32api.OpenProcess(0x1000, False, os.getpid()))) else "handle")

print(pywintypes.error is win32api.error, pywintypes.error.__mro__[1:], issubclass(pywintypes.error, OSError))
h = win32api.OpenProcess(0x1000, False, os.getpid())
print(type(h).__name__, bool(h), int(h) > 0, h.handle == int(h), h == int(h), repr(h).startswith("<PyHANDLE:"), str(h).startswith("<PyHANDLE:"))
n = int(h); print(win32api.CloseHandle(h), bool(h), int(h))
t(win32api.CloseHandle, n)
t(win32api.CloseHandle, 0x7ffffff0)
t(win32api.OpenProcess, 0x1000, False, 3)
t(win32api.OpenProcess, "x", False, 3)
h = win32api.OpenProcess(0x1000, False, os.getpid()); m = h.Detach(); print(m > 0, int(h), bool(h)); win32api.CloseHandle(m)
h = win32api.OpenProcess(0x1000, False, os.getpid()); print(h.Close(), h.Close(), int(h))
print(win32api.GetCurrentProcessId() == os.getpid(), win32api.GetCurrentProcess(), win32api.GetComputerName() == os.environ["COMPUTERNAME"], win32api.GetUserName() == os.environ.get("USERNAME"))
print(win32api.STD_INPUT_HANDLE, win32api.STD_OUTPUT_HANDLE, win32api.STD_ERROR_HANDLE, win32con.CREATE_NO_WINDOW, win32con.PROCESS_TERMINATE)
print(win32api.GetStdHandle(-11) == msvcrt.get_osfhandle(1), win32api.SetStdHandle(-11, msvcrt.get_osfhandle(1)))
print(win32api.FormatMessage(5) == ctypes.FormatError(5) + "\r\n", win32api.GetLastError() >= 0, win32api.GetSystemDirectory().lower().endswith("system32"), win32api.GetWindowsDirectory().lower())
job = win32job.CreateJobObject(None, "")
print(type(job).__name__, win32job.IsProcessInJob(win32api.GetCurrentProcess(), job))
info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
print(info)
info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | win32job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS | win32job.JOB_OBJECT_LIMIT_PROCESS_TIME
info["BasicLimitInformation"]["ActiveProcessLimit"] = 7
info["BasicLimitInformation"]["PerProcessUserTimeLimit"] = 10**9
print(win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info))
print(win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation))
print(win32job.QueryInformationJobObject(job, win32job.JobObjectBasicLimitInformation))
print(win32job.QueryInformationJobObject(job, win32job.JobObjectBasicAccountingInformation))
print(win32job.QueryInformationJobObject(job, win32job.JobObjectBasicUIRestrictions))
t(win32job.SetInformationJobObject, job, win32job.JobObjectExtendedLimitInformation, {})

print(win32job.TerminateJobObject(job, 1))
t(win32job.AssignProcessToJobObject, 0, 0)
print({k: v for k, v in vars(win32job).items() if k[0] != "_" and isinstance(v, int)})
win32api.CloseHandle(job)
print(pywintypes.error(5, "f", "x"), pywintypes.error(1).args)
h=pywintypes.HANDLE(); print(repr(h), str(h), type(h), type(h).__mro__, type(h).__module__); print(bool(h), h.handle)
h=win32api.OpenProcess(0x1000,False,__import__("os").getpid()); print(hash(h)==int(h), repr(h)==f"<PyHANDLE:{int(h)}>", h==h, h!=0, h==None)
try: h<3
except Exception as e: print(repr(e))
for f in (lambda: h.zz, lambda: win32api.OpenProcess(), lambda: win32api.OpenProcess(1,2), lambda: win32api.CloseHandle("a"), lambda: win32api.CloseHandle(None), lambda: win32job.CreateJobObject(), lambda: win32job.CreateJobObject(3,""), lambda: win32job.TerminateJobObject(None,1), lambda: win32job.QueryInformationJobObject(0,9), lambda: win32job.SetInformationJobObject(0,2,{"a":1}), lambda: win32api.SetStdHandle(1,2), lambda: win32api.FormatMessage(99999)):
    try: print("ok", f())
    except Exception as e: print(type(e).__name__, e)
e=pywintypes.error(5,"f","x"); print(repr(e), e.winerror, e.funcname, e.strerror, pywintypes.error().args, pywintypes.error().winerror, pywintypes.error.__module__)
try: win32api.CloseHandle(0x7ffffff0)
except pywintypes.error as x: print(x, x.args[2]==ctypes.FormatError(6), repr(ctypes.FormatError(6)))

