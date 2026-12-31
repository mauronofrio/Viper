"""The part of pywin32's win32api that Viper has: processes, handles, names and messages."""
import ctypes as _ctypes
from ctypes import c_uint32 as _dword, c_int as _int, c_void_p as _ptr, c_wchar_p as _text

from pywintypes import PyHANDLE as _PyHANDLE, _fail, _number, error

STD_INPUT_HANDLE, STD_OUTPUT_HANDLE, STD_ERROR_HANDLE = -10, -11, -12
NameUnknown, NameFullyQualifiedDN, NameSamCompatible, NameDisplay = 0, 1, 2, 3


def _function(dll, name, result, *arguments):
    f = getattr(dll, name)
    f.restype, f.argtypes = result, arguments
    return f


_kernel = _ctypes.WinDLL("kernel32", use_last_error=True)
_user = _ctypes.WinDLL("advapi32", use_last_error=True)
_open = _function(_kernel, "OpenProcess", _ptr, _dword, _int, _dword)
_close = _function(_kernel, "CloseHandle", _int, _ptr)
_terminate = _function(_kernel, "TerminateProcess", _int, _ptr, _dword)
_get_std = _function(_kernel, "GetStdHandle", _ptr, _dword)
_set_std = _function(_kernel, "SetStdHandle", _int, _dword, _ptr)
_computer = _function(_kernel, "GetComputerNameW", _int, _ptr, _ptr)
_system = _function(_kernel, "GetSystemDirectoryW", _dword, _ptr, _dword)
_windows = _function(_kernel, "GetWindowsDirectoryW", _dword, _ptr, _dword)
_module = _function(_kernel, "GetModuleFileNameW", _dword, _ptr, _ptr, _dword)
_user_name = _function(_user, "GetUserNameW", _int, _ptr, _ptr)
_format = _function(_kernel, "FormatMessageW", _dword, _dword, _ptr, _dword, _dword, _ptr, _dword, _ptr)


def _exactly(name, args, count):
    if len(args) != count:
        raise TypeError(f"{name}() takes exactly {count} argument{'s' * (count != 1)} ({len(args)} given)")
    return args


def _whole(name, position, value):
    if not hasattr(type(value), "__index__"):
        raise TypeError(f"{name}() argument {position} must be int, not {type(value).__name__}")
    return value.__index__()


def OpenProcess(*args):
    access, inherit, pid = _exactly("OpenProcess", args, 3)
    access, inherit, pid = _whole("OpenProcess", 1, access), _whole("OpenProcess", 2, inherit), _whole("OpenProcess", 3, pid)
    return _PyHANDLE(_open(access & 0xffffffff, inherit, pid & 0xffffffff) or _fail("OpenProcess"))


def CloseHandle(*args):
    handle, = _exactly("CloseHandle", args, 1)
    if isinstance(handle, _PyHANDLE):
        handle.Close()
    elif (value := _number(handle)) and not _close(value):
        _fail("CloseHandle")


def TerminateProcess(*args):
    handle, code = _exactly("TerminateProcess", args, 2)
    if not _terminate(_number(handle), _whole("TerminateProcess", 2, code) & 0xffffffff):
        _fail("TerminateProcess")


def GetCurrentProcess(): return -1
def GetCurrentProcessId(): return _kernel.GetCurrentProcessId() & 0xffffffff
def GetCurrentThreadId(): return _kernel.GetCurrentThreadId() & 0xffffffff
def GetLastError(): return _ctypes.get_last_error()
def GetTickCount(): return _kernel.GetTickCount() & 0xffffffff


def GetStdHandle(*args):
    value = _get_std(_whole("GetStdHandle", 1, _exactly("GetStdHandle", args, 1)[0]) & 0xffffffff) or 0
    return _fail("GetStdHandle") if value == _ptr(-1).value else value


def SetStdHandle(*args):
    which, handle = _exactly("SetStdHandle", args, 2)
    if not _set_std(_whole("SetStdHandle", 1, which) & 0xffffffff, _number(handle)):
        _fail("SetStdHandle")


def _name(function, caller):
    size, text = _dword(1024), _ctypes.create_unicode_buffer(1024)
    if not function(text, _ctypes.byref(size)):
        _fail(caller)
    return text.value


def GetComputerName(): return _name(_computer, "GetComputerName")
def GetUserName(): return _name(_user_name, "GetUserName")


def _folder(function, caller):
    text = _ctypes.create_unicode_buffer(1024)
    if not function(text, 1024):
        _fail(caller)
    return text.value


def GetSystemDirectory(): return _folder(_system, "GetSystemDirectory")
def GetWindowsDirectory(): return _folder(_windows, "GetWindowsDirectory")


def GetModuleFileName(*args):
    module, = _exactly("GetModuleFileName", args, 1)
    text = _ctypes.create_unicode_buffer(32768)
    if not _module(_number(module), text, 32768):
        _fail("GetModuleFileName")
    return text.value


def FormatMessage(code=0, /, *rest):
    if rest:
        raise NotImplementedError("Viper has win32api.FormatMessage with the number of an error only")
    text = _ctypes.create_unicode_buffer(32768)
    if not _format(0x1200, None, (code or _ctypes.get_last_error()) & 0xffffffff, 0, text, 32768, None):      # of the system, without the values that it asks for
        _fail("FormatMessageW")
    return text.value


def __getattr__(name):
    raise AttributeError(f"module 'win32api' has no attribute '{name}' (Viper has only a part of pywin32)")
