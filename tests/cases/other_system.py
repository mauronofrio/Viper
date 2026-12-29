import sys
names = []
try:
    import _winapi
except ImportError:
    names.append("_winapi")
try:
    import msvcrt
except ImportError:
    names.append("msvcrt")
try:
    import posix
except ImportError:
    names.append("posix")
try:
    import winreg
except ModuleNotFoundError as e:
    names.append(str(e))
try:
    import _posixsubprocess
except ModuleNotFoundError as e:
    names.append(str(e))
print(names)
