"""The part of CPython's _winapi that runs programs."""
import os

import _proc

ABOVE_NORMAL_PRIORITY_CLASS, BELOW_NORMAL_PRIORITY_CLASS, HIGH_PRIORITY_CLASS = 0x8000, 0x4000, 0x80
IDLE_PRIORITY_CLASS, NORMAL_PRIORITY_CLASS, REALTIME_PRIORITY_CLASS = 0x40, 0x20, 0x100
CREATE_NEW_CONSOLE, CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW, DETACHED_PROCESS = 0x10, 0x200, 0x8000000, 8
CREATE_DEFAULT_ERROR_MODE, CREATE_BREAKAWAY_FROM_JOB = 0x4000000, 0x1000000
STD_INPUT_HANDLE, STD_OUTPUT_HANDLE, STD_ERROR_HANDLE = 0xFFFFFFF6, 0xFFFFFFF5, 0xFFFFFFF4
SW_HIDE, STARTF_USESTDHANDLES, STARTF_USESHOWWINDOW, STARTF_FORCEONFEEDBACK, STARTF_FORCEOFFFEEDBACK = 0, 0x100, 1, 0x40, 0x80
DUPLICATE_CLOSE_SOURCE, DUPLICATE_SAME_ACCESS = 1, 2
INFINITE, WAIT_OBJECT_0, WAIT_TIMEOUT, WAIT_ABANDONED_0, STILL_ACTIVE = 0xFFFFFFFF, 0, 258, 128, 259
FILE_TYPE_UNKNOWN, FILE_TYPE_DISK, FILE_TYPE_CHAR, FILE_TYPE_PIPE, FILE_TYPE_REMOTE = 0, 1, 2, 3, 0x8000
NULL = 0


def _check(r):
    if type(r) is tuple and len(r) == 3:
        raise OSError(r[1], r[2], None, r[0])
    return r


def NeedCurrentDirectoryForExePath(exe_name): return "\\" in exe_name or not any(k.upper() == "NODEFAULTCURRENTDIRECTORYINEXEPATH" for k in os.environ)
def CloseHandle(handle): _check(_proc.close_handle(int(handle)))
def GetCurrentProcess(): return -1
def GetFileType(handle): return _proc.file_type(int(handle))
def GetStdHandle(std_handle): return _proc.std_handle(std_handle)
def GetExitCodeProcess(process): return _check(_proc.exit_code(int(process)))
def TerminateProcess(handle, exit_code): _check(_proc.terminate(int(handle), exit_code))
def WaitForSingleObject(handle, milliseconds): return _proc.wait(int(handle), milliseconds)
def CreatePipe(pipe_attrs, size): return _check(_proc.pipe())


def DuplicateHandle(source_process, source, target_process, access, inherit, options=0):
    return _check(_proc.duplicate(source_process, int(source), target_process, access, inherit, options))


def CreateProcess(name, command_line, proc_attrs, thread_attrs, inherit_handles, creation_flags, env_mapping, current_directory, startup_info):
    if env_mapping is None:
        env_mapping = os.environ                    # with the changes made by the program
    env = []
    for k, v in env_mapping.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise TypeError("environment can only contain strings")
        if "=" in k[1:] or not k:
            raise ValueError("illegal environment variable name")
        env.append(f"{k}={v}")
    s = startup_info
    handles = (s.lpAttributeList or {}).get("handle_list") or [] if getattr(s, "lpAttributeList", None) else []
    info = (s.dwFlags, int(s.hStdInput or 0), int(s.hStdOutput or 0), int(s.hStdError or 0), s.wShowWindow, [int(h) for h in handles])
    return _check(_proc.create(name, command_line, bool(inherit_handles), creation_flags, env, current_directory, info))
