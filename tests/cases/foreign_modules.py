# Modules that exist only on another system: the program builds, and the import fails when it runs.
import sys, platform


def registry():
    import winreg
    return winreg.HKEY_CURRENT_USER is not None
def users():
    import posix
    return posix.getpid() > 0
def beep():
    from winsound import MB_OK
    return MB_OK
if platform.system() == "Nowhere":
    import winreg, posix
for f, there in (registry, sys.platform == "win32"), (users, sys.platform != "win32"), (beep, sys.platform == "win32"):
    try: print(f.__name__, bool(f()) is not None and there)
    except ModuleNotFoundError as e: print(f.__name__, not there, type(e).__name__, e.name)
if sys.platform == "win32": raise SystemExit
from winreg import *
