import sys, os
if sys.platform != "win32":
    print("only Windows"); raise SystemExit
import winreg, winsound
from winreg import *


def attempt(f):
    try:
        return f()
    except OSError as e:
        return type(e).__name__, e.winerror
    except (TypeError, ValueError) as e:
        return type(e).__name__


with OpenKey(HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
    print(QueryValueEx(k, "CurrentBuild"), QueryValueEx(k, "InstallDate")[1], QueryValueEx(k, "SystemRoot"), QueryInfoKey(k)[0] > 10, EnumKey(k, 0), bool(k))
print(bool(k), attempt(lambda: OpenKey(HKEY_CURRENT_USER, "Software\\no such key")), attempt(lambda: QueryValueEx(HKEY_CURRENT_USER, "nothing")))
name = f"Software\\ViperTest_{os.getpid()}"          # gone at the next start of the user's session, and deleted below
k = CreateKeyEx(HKEY_CURRENT_USER, name, 0, KEY_ALL_ACCESS)
try:
    for n, t, v in (("text", REG_SZ, "héllo"), ("num", REG_DWORD, 4000000000), ("big", REG_QWORD, 2**63 + 5), ("bin", REG_BINARY, b"\0\1\2"), ("many", REG_MULTI_SZ, ["a", "", "c"]), ("exp", REG_EXPAND_SZ, "%TEMP%\\x"), ("none", REG_BINARY, None), ("nul", REG_DWORD, None), ("e", REG_SZ, "")):
        SetValueEx(k, n, 0, t, v)
        print(n, QueryValueEx(k, n))
    print([EnumValue(k, i)[0] for i in range(9)], attempt(lambda: EnumValue(k, 99)), QueryInfoKey(k)[:2])
    SetValue(k, "sub", REG_SZ, "default"); print(QueryValue(k, "sub"), EnumKey(k, 0), attempt(lambda: DeleteKey(HKEY_CURRENT_USER, name)))
    DeleteValue(k, "num"); print(attempt(lambda: QueryValueEx(k, "num")), attempt(lambda: SetValueEx(k, "x", 0, REG_SZ, 5)), attempt(lambda: SetValueEx(k, "x", 0, REG_BINARY, "s")))
    DeleteKey(k, "sub")
finally:
    CloseKey(k)
    DeleteKey(HKEY_CURRENT_USER, name)
print(attempt(lambda: OpenKey(HKEY_CURRENT_USER, name)), ExpandEnvironmentStrings("%SystemRoot%\\x"), HKEY_CLASSES_ROOT == 0x80000000, KEY_READ, KEY_WOW64_64KEY, type(k).__name__, winsound.SND_ASYNC, winsound.MB_ICONHAND)
