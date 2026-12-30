"""CPython's _winapi: programs, pipes and shared memory."""
import os

import _mp
import _os
import _proc

_host_constants_ = None


def _check(r):
    if type(r) is tuple and len(r) == 3:
        raise OSError(r[1], r[2], None, r[0])
    return r


def NeedCurrentDirectoryForExePath(exe_name): return "\\" in exe_name or not any(k.upper() == "NODEFAULTCURRENTDIRECTORYINEXEPATH" for k in os.environ)
def CreateJunction(src_path, dst_path, /):
    for i, p in enumerate((src_path, dst_path), 1):
        if not isinstance(p, str):
            raise TypeError(f"CreateJunction() argument {i} must be str, not {type(p).__name__}")
    _os.junction(src_path, dst_path)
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


class Overlapped:
    """An operation under way on a pipe."""

    def __init__(self, op): self._op, self.event = op, _mp.ov_event(op)
    def cancel(self): _mp.ov_cancel(self._op)
    def GetOverlappedResult(self, wait, /): return _mp.ov_result(self._op, wait)

    def getbuffer(self):
        r = _mp.ov_data(self._op)
        if r is None:
            raise ValueError("can't get read buffer before GetOverlappedResult() signals the operation completed")
        return r


Overlapped.__module__ = "_winapi"


def ReadFile(handle, size, overlapped=False):
    r, err = _mp.read(int(handle), size, overlapped)
    return Overlapped(r) if overlapped else r, err


def WriteFile(handle, buffer, overlapped=False):
    r, err = _mp.write(int(handle), buffer, overlapped)
    return Overlapped(r) if overlapped else r, err


def ConnectNamedPipe(handle, overlapped=False):
    r = _mp.connect(int(handle), overlapped)
    return Overlapped(r) if overlapped else None


def GetLastError():
    global _last
    r, _last = _last, None                          # of the mapping just made, or of the last call
    return _mp.last_error() if r is None else r


def CreateFileMapping(file_handle, security_attributes, protect, max_size_high, max_size_low, name, /):
    global _last
    h, _last = _mp.create_mapping(-1 if file_handle == INVALID_HANDLE_VALUE else int(file_handle), protect, max_size_high << 32 | max_size_low, name)
    return h


_last = None
def OpenProcess(desired_access, inherit_handle, process_id, /): return _mp.open_process(desired_access, inherit_handle, process_id)
def CreateFile(file_name, desired_access, share_mode, security_attributes, creation_disposition, flags_and_attributes, template_file, /): return _mp.create_file(file_name, desired_access, share_mode, creation_disposition, flags_and_attributes)
def CreateNamedPipe(name, open_mode, pipe_mode, max_instances, out_buffer_size, in_buffer_size, default_timeout, security_attributes, /): return _mp.named_pipe(name, open_mode, pipe_mode, max_instances, out_buffer_size, in_buffer_size, default_timeout)
def SetNamedPipeHandleState(named_pipe, mode, max_collection_count, collect_data_timeout, /): _mp.pipe_state(int(named_pipe), mode, max_collection_count, collect_data_timeout)
def WaitNamedPipe(name, timeout, /): _mp.wait_pipe(name, timeout)
def PeekNamedPipe(handle, size=0, /): return _mp.peek(int(handle), size)
def WaitForMultipleObjects(handle_seq, wait_flag, milliseconds=INFINITE, /): return _mp.wait_many(handle_seq, wait_flag, milliseconds)
def OpenFileMapping(desired_access, inherit_handle, name, /): return _mp.open_mapping(desired_access, inherit_handle, name)
def MapViewOfFile(file_map, desired_access, file_offset_high, file_offset_low, number_bytes, /): return _mp.map_view(int(file_map), desired_access, file_offset_high << 32 | file_offset_low, number_bytes)
def UnmapViewOfFile(address, /): _mp.unmap_view(address)
def VirtualQuerySize(address, /): return _mp.view_size(address)


def BatchedWaitForMultipleObjects(handle_seq, wait_all, milliseconds=INFINITE, /):
    import time
    hs, end = list(handle_seq), None if milliseconds == INFINITE else time.monotonic() + milliseconds / 1000
    parts = [hs[i:i + 60] for i in range(0, len(hs), 60)]
    if wait_all:
        for p in parts:
            if _mp.wait_many(p, True, INFINITE if end is None else max(0, int((end - time.monotonic()) * 1000))) == WAIT_TIMEOUT:
                raise TimeoutError(10060, "Operation timed out", None, WAIT_TIMEOUT)
        return None
    while True:                                     # a look at every part, then a short sleep on the first
        found = [i * 60 + r % 128 for i, p in enumerate(parts) if (r := _mp.wait_many(p, False, 0)) != WAIT_TIMEOUT]
        if found:
            return found
        left = 10 if end is None else min(10, int((end - time.monotonic()) * 1000))
        if left <= 0:
            raise OSError(22, "The wait operation timed out", None, WAIT_TIMEOUT)
        _mp.wait_many(parts[0], False, left)
