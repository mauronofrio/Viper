"""pywin32's win32job for Viper: jobs, groups of processes that Windows limits and ends together."""
import ctypes as _ctypes
from ctypes import c_uint32 as _dword, c_int as _int, c_int64 as _long, c_size_t as _size, c_uint64 as _count, c_void_p as _ptr, c_wchar_p as _text

from pywintypes import PyHANDLE as _PyHANDLE, _fail, _number, error
from win32api import _exactly, _function, _kernel, _whole

UNICODE = 1
JOB_OBJECT_ASSIGN_PROCESS = 1
JOB_OBJECT_SET_ATTRIBUTES = 2
JOB_OBJECT_QUERY = 4
JOB_OBJECT_TERMINATE = 8
JOB_OBJECT_SET_SECURITY_ATTRIBUTES = 16
JOB_OBJECT_ALL_ACCESS = 2031679
JOB_OBJECT_TERMINATE_AT_END_OF_JOB = 0
JOB_OBJECT_POST_AT_END_OF_JOB = 1
JOB_OBJECT_MSG_END_OF_JOB_TIME = 1
JOB_OBJECT_MSG_END_OF_PROCESS_TIME = 2
JOB_OBJECT_MSG_ACTIVE_PROCESS_LIMIT = 3
JOB_OBJECT_MSG_ACTIVE_PROCESS_ZERO = 4
JOB_OBJECT_MSG_NEW_PROCESS = 6
JOB_OBJECT_MSG_EXIT_PROCESS = 7
JOB_OBJECT_MSG_ABNORMAL_EXIT_PROCESS = 8
JOB_OBJECT_MSG_PROCESS_MEMORY_LIMIT = 9
JOB_OBJECT_MSG_JOB_MEMORY_LIMIT = 10
JOB_OBJECT_LIMIT_WORKINGSET = 1
JOB_OBJECT_LIMIT_PROCESS_TIME = 2
JOB_OBJECT_LIMIT_JOB_TIME = 4
JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 8
JOB_OBJECT_LIMIT_AFFINITY = 16
JOB_OBJECT_LIMIT_PRIORITY_CLASS = 32
JOB_OBJECT_LIMIT_PRESERVE_JOB_TIME = 64
JOB_OBJECT_LIMIT_SCHEDULING_CLASS = 128
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 256
JOB_OBJECT_LIMIT_JOB_MEMORY = 512
JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 1024
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 2048
JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 4096
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 8192
JOB_OBJECT_LIMIT_VALID_FLAGS = 524287
JOB_OBJECT_BASIC_LIMIT_VALID_FLAGS = 255
JOB_OBJECT_EXTENDED_LIMIT_VALID_FLAGS = 32767
JOB_OBJECT_UILIMIT_NONE = 0
JOB_OBJECT_UILIMIT_HANDLES = 1
JOB_OBJECT_UILIMIT_READCLIPBOARD = 2
JOB_OBJECT_UILIMIT_WRITECLIPBOARD = 4
JOB_OBJECT_UILIMIT_SYSTEMPARAMETERS = 8
JOB_OBJECT_UILIMIT_DISPLAYSETTINGS = 16
JOB_OBJECT_UILIMIT_GLOBALATOMS = 32
JOB_OBJECT_UILIMIT_DESKTOP = 64
JOB_OBJECT_UILIMIT_EXITWINDOWS = 128
JOB_OBJECT_UILIMIT_ALL = 1023
JOB_OBJECT_UI_VALID_FLAGS = 1023
JOB_OBJECT_SECURITY_NO_ADMIN = 1
JOB_OBJECT_SECURITY_RESTRICTED_TOKEN = 2
JOB_OBJECT_SECURITY_ONLY_TOKEN = 4
JOB_OBJECT_SECURITY_FILTER_TOKENS = 8
JOB_OBJECT_SECURITY_VALID_FLAGS = 15
JobObjectBasicAccountingInformation = 1
JobObjectBasicLimitInformation = 2
JobObjectBasicProcessIdList = 3
JobObjectBasicUIRestrictions = 4
JobObjectSecurityLimitInformation = 5
JobObjectEndOfJobTimeInformation = 6
JobObjectAssociateCompletionPortInformation = 7
JobObjectBasicAndIoAccountingInformation = 8
JobObjectExtendedLimitInformation = 9
JobObjectJobSetInformation = 10
MaxJobObjectInfoClass = 52


class _Basic(_ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", _long), ("PerJobUserTimeLimit", _long), ("LimitFlags", _dword), ("MinimumWorkingSetSize", _size), ("MaximumWorkingSetSize", _size),
                ("ActiveProcessLimit", _dword), ("Affinity", _size), ("PriorityClass", _dword), ("SchedulingClass", _dword)]


class _Io(_ctypes.Structure):
    _fields_ = [(name, _count) for name in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _Extended(_ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _Basic), ("IoInfo", _Io), ("ProcessMemoryLimit", _size), ("JobMemoryLimit", _size), ("PeakProcessMemoryUsed", _size), ("PeakJobMemoryUsed", _size)]


class _Accounting(_ctypes.Structure):
    _fields_ = [(name, _long) for name in ("TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime", "ThisPeriodTotalKernelTime")] + [
        (name, _dword) for name in ("TotalPageFaultCount", "TotalProcesses", "ActiveProcesses", "TotalTerminatedProcesses")]


class _BasicAndIo(_ctypes.Structure):
    _fields_ = [("BasicInfo", _Accounting), ("IoInfo", _Io)]


class _Restrictions(_ctypes.Structure):
    _fields_ = [("UIRestrictionsClass", _dword)]


_KINDS = {1: (_Accounting, "JOBOBJECT_BASIC_ACCOUNTING_INFORMATION"), 2: (_Basic, "JOBOBJECT_BASIC_LIMIT_INFORMATION"), 4: (_Restrictions, "JOBOBJECT_BASIC_UI_RESTRICTIONS"),
          8: (_BasicAndIo, "JOBOBJECT_BASIC_AND_IO_ACCOUNTING_INFORMATION"), 9: (_Extended, "JOBOBJECT_EXTENDED_LIMIT_INFORMATION")}
_NAMES = {_Basic: "JOBOBJECT_BASIC_LIMIT_INFORMATION", _Io: "IO_COUNTERS", _Accounting: "JOBOBJECT_BASIC_ACCOUNTING_INFORMATION"}
_create = _function(_kernel, "CreateJobObjectW", _ptr, _ptr, _text)
_open = _function(_kernel, "OpenJobObjectW", _ptr, _dword, _int, _text)
_assign = _function(_kernel, "AssignProcessToJobObject", _int, _ptr, _ptr)
_terminate = _function(_kernel, "TerminateJobObject", _int, _ptr, _dword)
_inside = _function(_kernel, "IsProcessInJob", _int, _ptr, _ptr, _ptr)
_query = _function(_kernel, "QueryInformationJobObject", _int, _ptr, _int, _ptr, _dword, _ptr)
_set = _function(_kernel, "SetInformationJobObject", _int, _ptr, _int, _ptr, _dword)


def _as_dict(data):
    return {name: _as_dict(value) if isinstance(value := getattr(data, name), _ctypes.Structure) else value for name, _ in data._fields_}


def _fill(data, values, title):
    if not isinstance(values, dict):
        raise TypeError(f"{title} must be a dict")
    names = [name for name, _ in data._fields_]
    for i, name in enumerate(names):
        if name not in values:
            raise TypeError(f"{title}() missing required argument '{name}' (pos {i + 1})")
    for name in values:
        if name not in names:
            raise TypeError(f"{title}() got an unexpected keyword argument '{name}'")
    for name in names:
        inner = getattr(data, name)
        if isinstance(inner, _ctypes.Structure):
            _fill(inner, values[name], _NAMES[type(inner)])
        else:
            setattr(data, name, values[name])


def _kind(number):
    if number not in _KINDS:
        raise NotImplementedError(f"Job information class {number} is not supported yet")
    return _KINDS[number]


def CreateJobObject(*args):
    security, name = _exactly("CreateJobObject", args, 2)
    if security is not None:
        raise TypeError("The object is not a PySECURITY_ATTRIBUTES object")
    return _PyHANDLE(_create(None, name) or _fail("CreateJobObject"))


def OpenJobObject(*args):
    access, inherit, name = _exactly("OpenJobObject", args, 3)
    return _PyHANDLE(_open(access, inherit, name) or _fail("OpenJobObject"))


def AssignProcessToJobObject(*args):
    job, process = _exactly("AssignProcessToJobObject", args, 2)
    if not _assign(_number(job), _number(process)):
        _fail("AssignProcessToJobObject")


def TerminateJobObject(*args):
    job, code = _exactly("TerminateJobObject", args, 2)
    if not _terminate(_number(job), _whole("TerminateJobObject", 2, code) & 0xffffffff):
        _fail("TerminateJobObject")


def IsProcessInJob(*args):
    process, job = _exactly("IsProcessInJob", args, 2)
    result = _int()
    if not _inside(_number(process), _number(job), _ctypes.byref(result)):
        _fail("IsProcessInJob")
    return result.value != 0


def QueryInformationJobObject(*args):
    job, number = _exactly("QueryInformationJobObject", args, 2)
    job, data = _number(job), _kind(number)[0]()
    if not _query(job, number, _ctypes.byref(data), _ctypes.sizeof(data), None):
        _fail("QueryInformationJobObject")
    return _as_dict(data)


def SetInformationJobObject(*args):
    job, number, values = _exactly("SetInformationJobObject", args, 3)
    job, (kind, title) = _number(job), _kind(number)
    data = kind()
    _fill(data, values, title)
    if not _set(job, number, _ctypes.byref(data), _ctypes.sizeof(data)):
        _fail("SetInformationJobObject")


def __getattr__(name):
    raise AttributeError(f"module 'win32job' has no attribute '{name}' (Viper has only a part of pywin32)")
