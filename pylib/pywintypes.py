"""The part of pywin32's pywintypes that Viper has: handles and errors."""
import ctypes as _ctypes

TRUE, FALSE = 1, 0
WAVE_FORMAT_PCM = 1
_close = _ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle
_close.argtypes = [_ctypes.c_void_p]


class error(Exception):
    def __init__(self, *args, **kwargs):
        self.winerror, self.funcname, self.strerror = (args + (None,) * 3)[:3]
        Exception.__init__(self, *args, **kwargs)


class com_error(Exception):
    def __init__(self, *args, **kwargs):
        self.hresult, self.strerror, self.excepinfo, self.argerror = (args + (None,) * 4)[:4]
        Exception.__init__(self, *args, **kwargs)


def _fail(name, code=None):
    code = _ctypes.get_last_error() if code is None else code
    raise error(code, name, _ctypes.FormatError(code))


class PyHANDLE:
    """A handle of Windows, closed when nothing refers to it any more."""
    __module__ = "builtins"
    __slots__ = ("_value",)

    def __init__(self, value=0): self._value = value

    @property
    def handle(self): return self._value

    def Close(self):
        value, self._value = self._value, 0
        if value and not _close(value):
            _fail("CloseHandle")

    close = Close

    def Detach(self):
        value, self._value = self._value, 0
        return value

    def __del__(self):
        value, self._value = self._value, 0
        if value:
            _close(value)

    def __int__(self): return self._value
    def __bool__(self): return self._value != 0
    def __repr__(self): return f"<PyHANDLE:{self._value}>"

    def __eq__(self, other):
        if isinstance(other, PyHANDLE):
            return self._value == other._value
        return self._value == other if isinstance(other, int) else False

    __hash__ = object.__hash__


HANDLEType = PyHANDLE


def HANDLE(): return PyHANDLE()


def _number(handle):
    if handle is None:
        return 0
    if isinstance(handle, (int, PyHANDLE)):
        return int(handle)
    raise TypeError("The object is not a PyHANDLE object")


def __getattr__(name):
    raise AttributeError(f"module 'pywintypes' has no attribute '{name}' (Viper has only a part of pywin32)")
