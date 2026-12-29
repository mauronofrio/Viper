import sys

import _win

if sys.platform != "win32":
    raise ModuleNotFoundError("No module named 'winreg'", name="winreg")

_host_constants_ = None
error = OSError
(HKEY_CLASSES_ROOT, HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, HKEY_USERS, HKEY_PERFORMANCE_DATA, HKEY_CURRENT_CONFIG,
 HKEY_DYN_DATA) = [0xFFFFFFFF80000000 + i for i in range(7)]
REG_NONE, REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD, REG_DWORD_BIG_ENDIAN, REG_LINK, REG_MULTI_SZ = range(8)
REG_RESOURCE_LIST, REG_FULL_RESOURCE_DESCRIPTOR, REG_RESOURCE_REQUIREMENTS_LIST, REG_QWORD = range(8, 12)
REG_DWORD_LITTLE_ENDIAN, REG_QWORD_LITTLE_ENDIAN = REG_DWORD, REG_QWORD
KEY_QUERY_VALUE, KEY_SET_VALUE, KEY_CREATE_SUB_KEY, KEY_ENUMERATE_SUB_KEYS, KEY_NOTIFY, KEY_CREATE_LINK = 1, 2, 4, 8, 16, 32
KEY_WOW64_64KEY, KEY_WOW64_32KEY = 256, 512
KEY_READ = KEY_EXECUTE = 0x20019
KEY_WRITE, KEY_ALL_ACCESS = 0x20006, 0xF003F
REG_OPTION_RESERVED = REG_OPTION_NON_VOLATILE = 0
REG_OPTION_VOLATILE, REG_OPTION_CREATE_LINK, REG_OPTION_BACKUP_RESTORE, REG_OPTION_OPEN_LINK = 1, 2, 4, 8


class PyHKEY:
    def __init__(self, handle): self.handle = handle
    def __int__(self): return self.handle
    def __bool__(self): return self.handle != 0
    def __hash__(self): return hash(self.handle)
    def __eq__(self, other): return isinstance(other, PyHKEY) and self.handle == other.handle
    def __enter__(self): return self
    def __exit__(self, *exc): self.Close()
    def __repr__(self): return f"<PyHKEY:0x{self.handle:016X}>"

    def Close(self):
        h, self.handle = self.handle, 0
        if h:
            _win.close(h)

    def Detach(self):
        h, self.handle = self.handle, 0
        return h

    def __del__(self):
        try:
            self.Close()
        except OSError:
            pass


HKEYType = PyHKEY


def _key(k):
    if isinstance(k, PyHKEY):
        return k.handle
    if isinstance(k, int):
        return k - 2**64 if k >= 2**63 else k
    raise TypeError("The object is not a PyHKEY object")


def ConnectRegistry(computer_name, key): return PyHKEY(_win.connect(computer_name, _key(key)))
def OpenKey(key, sub_key, reserved=0, access=KEY_READ): return PyHKEY(_win.open(_key(key), sub_key, reserved, access))
OpenKeyEx = OpenKey
def CreateKey(key, sub_key): return PyHKEY(_win.create(_key(key), sub_key, 0, KEY_WRITE))
def CreateKeyEx(key, sub_key, reserved=0, access=KEY_WRITE): return PyHKEY(_win.create(_key(key), sub_key, reserved, access))
def CloseKey(key): key.Close() if isinstance(key, PyHKEY) else _win.close(_key(key))
def FlushKey(key): _win.flush(_key(key))
def DeleteKey(key, sub_key): _win.delete_key(_key(key), sub_key, KEY_WOW64_64KEY)
def DeleteKeyEx(key, sub_key, access=KEY_WOW64_64KEY, reserved=0): _win.delete_key(_key(key), sub_key, access)
def DeleteValue(key, value): _win.delete_value(_key(key), value)
def EnumKey(key, index): return _win.enum_key(_key(key), index)
def EnumValue(key, index): return _win.enum_value(_key(key), index)
def QueryInfoKey(key): return _win.info(_key(key))
def QueryValueEx(key, name): return _win.query(_key(key), name)
def ExpandEnvironmentStrings(string): return _win.expand(string)


def QueryValue(key, sub_key):
    if sub_key:
        with OpenKey(key, sub_key) as k:
            return QueryValue(k, None)
    try:
        value, kind = _win.query(_key(key), None)
    except FileNotFoundError:
        return ""
    if kind != REG_SZ:
        raise OSError(None, "The data is invalid", None, 13)
    return value


def SetValue(key, sub_key, type, value):
    if type != REG_SZ:
        raise TypeError("type must be winreg.REG_SZ")
    if not isinstance(value, str):
        raise TypeError(f"SetValue() argument 4 must be str, not {value.__class__.__name__}")
    if sub_key:
        with CreateKey(key, sub_key) as k:
            _win.set(k.handle, None, REG_SZ, _pack(REG_SZ, value))
    else:
        _win.set(_key(key), None, REG_SZ, _pack(REG_SZ, value))


def _pack(kind, value):
    if kind in (REG_DWORD, REG_QWORD):
        if value is None:
            value = 0
        if not isinstance(value, int):
            raise ValueError("Could not convert the data to the specified type.")
        return value.to_bytes(4 if kind == REG_DWORD else 8, "little")
    if kind in (REG_SZ, REG_EXPAND_SZ):
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError("Could not convert the data to the specified type.")
        return (value + "\0").encode("utf-16-le")
    if kind == REG_MULTI_SZ:
        if value is None:
            value = []
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise ValueError("Could not convert the data to the specified type.")
        return "".join([x + "\0" for x in value] + ["\0"]).encode("utf-16-le")
    if value is None:
        return b""
    if isinstance(value, (str, int, float, list, tuple, dict)):
        raise TypeError(f"Objects of type '{value.__class__.__name__}' can not be used as binary registry values")
    return bytes(memoryview(value))


def SetValueEx(key, value_name, reserved, type, value): _win.set(_key(key), value_name, type, _pack(type, value))
def LoadKey(key, sub_key, file_name): raise NotImplementedError("Viper: winreg.LoadKey is not supported")
def SaveKey(key, file_name): raise NotImplementedError("Viper: winreg.SaveKey is not supported")
