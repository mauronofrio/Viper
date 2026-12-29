# names of os, sys, errno, msvcrt that few programs ask for
import errno
import os
import sys
import tempfile

d = tempfile.mkdtemp()
p = os.path.join(d, "f")
fd = os.open(p, os.O_CREAT | os.O_RDWR)
os.fchmod(fd, 0o444)
print(oct(os.fstat(fd).st_mode & 0o222), os.device_encoding(fd))
os.chmod(fd, 0o666)
print(os.access(p, os.W_OK))
os.close(fd)
r, w = os.pipe()
print(os.get_blocking(r))
os.set_blocking(r, False)
print(os.get_blocking(r))
os.set_blocking(r, True)
print(os.get_blocking(r))
os.close(r)
os.close(w)
for f in (os.get_blocking, lambda fd: os.fchmod(fd, 0o600), lambda fd: os.waitpid(fd, 0)):
    try:
        print(f(9999 if f is not os.waitpid else -5))
    except OSError as e:
        print(type(e).__name__, e.errno)
print(os.TMP_MAX > 1000, os.uname_result.__name__, os.statvfs_result.n_fields)
if sys.platform == "win32":
    import msvcrt
    import winreg
    print(all(x.endswith(":\\") for x in os.listdrives()), all(v.startswith("\\\\?\\Volume{") for v in os.listvolumes()), sorted(type(os.listmounts(v)).__name__ for v in os.listvolumes())[0])
    try:
        os.listmounts("nothing here")
    except OSError as e:
        print(e.winerror)
    with os.add_dll_directory(d) as x:
        print(repr(x) == f"<AddedDllDirectory({d!r})>")
    print(x)
    try:
        os.add_dll_directory("relative")
    except OSError as e:
        print(e.winerror)
    old = msvcrt.SetErrorMode(msvcrt.SEM_FAILCRITICALERRORS)
    print(msvcrt.GetErrorMode() & 1, winreg.REG_WHOLE_HIVE_VOLATILE, winreg.REG_NOTIFY_CHANGE_NAME, winreg.REG_NO_LAZY_FLUSH, errno.WSAEWOULDBLOCK)
    msvcrt.SetErrorMode(old)
print(errno.errorcode[errno.EAGAIN], errno.errorcode[errno.EPERM])
os.unlink(p)
os.rmdir(d)

print(sys.get_coroutine_origin_tracking_depth())
sys.set_coroutine_origin_tracking_depth(3)
print(sys.get_coroutine_origin_tracking_depth())
sys.set_coroutine_origin_tracking_depth(0)
try:
    sys.set_coroutine_origin_tracking_depth(-1)
except ValueError as e:
    print(e)
print(sys.hash_info.algorithm, sys.hash_info.hash_bits, sys.thread_info.name, sys.is_stack_trampoline_active(), sys.call_tracing(max, (3, 5)))
hook = sys.breakpointhook
sys.breakpointhook = lambda *a, **k: print("stop", a, k)
breakpoint()
breakpoint(1, x=2)
sys.breakpointhook = hook
os.environ["PYTHONBREAKPOINT"] = "0"
print(breakpoint(), sys.__breakpointhook__ is hook)


import asyncio


async def main(): return await asyncio.sleep(0, "debug")
print(asyncio.run(main(), debug=True))
s = staticmethod(len)
print(callable(s), callable(classmethod(len)), callable(property(len)))
