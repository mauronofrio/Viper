import abc
import sys
import _structseq
import _viper
from _os import name, sep, linesep, getcwd, chdir, cpu_count
import _os
from _collections_abc import _check_methods
from collections.abc import Mapping, MutableMapping

curdir, pardir, extsep = ".", "..", "."
altsep, pathsep, devnull, defpath = ("/", ";", "nul", ".;C:\\bin") if name == "nt" else (None, ":", "/dev/null", "/bin:/usr/bin")
F_OK, X_OK, W_OK, R_OK = 0, 1, 2, 4
SEEK_SET, SEEK_CUR, SEEK_END = 0, 1, 2
O_RDONLY, O_WRONLY, O_RDWR = 0, 1, 2
if sys.platform == "win32":
    O_APPEND, O_CREAT, O_TRUNC, O_EXCL, O_TEXT, O_BINARY, O_NOINHERIT = 8, 0x100, 0x200, 0x400, 0x4000, 0x8000, 0x80
    O_TEMPORARY, O_SHORT_LIVED, O_RANDOM, O_SEQUENTIAL = 0x40, 0x1000, 0x10, 0x20
else:
    O_CREAT, O_EXCL, O_NOCTTY, O_TRUNC, O_APPEND, O_NONBLOCK, O_CLOEXEC = 0o100, 0o200, 0o400, 0o1000, 0o2000, 0o4000, 0o2000000
error = OSError
supports_bytes_environ = False


class PathLike(abc.ABC):
    """Abstract base class for implementing the file system path protocol."""
    __slots__ = ()

    @abc.abstractmethod
    def __fspath__(self):
        """Return the file system path representation of the object."""
        raise NotImplementedError

    @classmethod
    def __subclasshook__(cls, subclass):
        if cls is PathLike:
            return _check_methods(subclass, "__fspath__")
        return NotImplemented

    __class_getitem__ = classmethod(type(list[int]))


def fspath(p):
    if isinstance(p, (str, bytes)):
        return p
    f = getattr(type(p), "__fspath__", None)
    if f is None:
        raise TypeError("expected str, bytes or os.PathLike object, not " + type(p).__name__)
    r = f(p)
    if not isinstance(r, (str, bytes)):
        raise TypeError(f"expected {type(p).__name__}.__fspath__() to return str or bytes, not {type(r).__name__}")
    return r


_fserrors = "surrogatepass" if sys.platform == "win32" else "surrogateescape"


def fsdecode(p):
    p = fspath(p)
    return p.decode("utf-8", _fserrors) if isinstance(p, bytes) else p


def fsencode(p):
    p = fspath(p)
    return p if isinstance(p, bytes) else p.encode("utf-8", _fserrors)


stat_result = _structseq.make("stat_result", "os", "st_mode st_ino st_dev st_nlink st_uid st_gid st_size st_atime st_mtime st_ctime",
                             "st_atime st_mtime st_ctime st_atime_ns st_mtime_ns st_ctime_ns" + (" st_birthtime st_birthtime_ns st_file_attributes st_reparse_tag" if name == "nt" else " st_blksize st_blocks st_rdev"), unnamed=3)
for _i, _f in enumerate(("st_atime", "st_mtime", "st_ctime")):      # made from a plain sequence, the times are its items
    setattr(stat_result, _f, property((lambda i: lambda self: self._extra[i] if i < len(self._extra) and self._extra[i] is not None else self[7 + i])(_i)))


def _no_dir_fd(fd):
    if fd is not None:
        if not hasattr(type(fd), "__index__"):
            raise TypeError(f"argument should be integer or None, not {type(fd).__name__}")
        raise NotImplementedError("dir_fd unavailable on this platform")


def _no_dir_fds(who, src, dst):
    if src is not None or dst is not None:
        raise NotImplementedError(who + ": src_dir_fd and dst_dir_fd unavailable on this platform")


def _unavailable(who, what): raise NotImplementedError(f"{who}: {what} unavailable on this platform")


def stat(path, *, dir_fd=None, follow_symlinks=True):
    _no_dir_fd(dir_fd)
    if type(path) is int and not follow_symlinks:
        raise ValueError("stat: cannot use fd and follow_symlinks together")
    if type(path) is int:
        return fstat(path)
    return _structseq.fast(stat_result, _os.stat(fspath(path), follow_symlinks), 10)


def lstat(path, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    return stat(path, follow_symlinks=False)


def access(path, mode, *, dir_fd=None, effective_ids=False, follow_symlinks=True):
    if not isinstance(path, (str, bytes)) and not hasattr(type(path), "__fspath__"):
        raise TypeError(f"access: path should be string, bytes or os.PathLike, not {type(path).__name__}")
    _no_dir_fd(dir_fd)
    if name == "nt":
        if not follow_symlinks:
            _unavailable("access", "follow_symlinks")
        if effective_ids:
            _unavailable("access", "effective_ids")
    path = fspath(path)
    if (b"\0" if isinstance(path, bytes) else "\0") in path:
        raise ValueError("access: embedded null character in path")
    return _os.access(path, mode, bool(effective_ids), bool(follow_symlinks))


class _Environ(MutableMapping):
    """os.environ: names are case-insensitive on Windows. The native layer hands _data to child processes."""

    def __init__(self, data): self._data = data

    def _key(self, k):
        if not isinstance(k, str):
            raise TypeError("str expected, not " + type(k).__name__)
        return k.upper() if name == "nt" else k

    def __getitem__(self, k):
        try:
            return self._data[self._key(k)]
        except KeyError:
            raise KeyError(k) from None

    def __setitem__(self, k, v):
        k = self._key(k)
        if not isinstance(v, str):
            raise TypeError("str expected, not " + type(v).__name__)
        if not k or "=" in k:
            raise ValueError("illegal environment variable name")
        if "\0" in k or "\0" in v:
            raise ValueError("embedded null character")
        self._data[k] = v

    def __delitem__(self, k):
        try:
            del self._data[self._key(k)]
        except KeyError:
            raise KeyError(k) from None

    def __contains__(self, k): return isinstance(k, str) and self._key(k) in self._data
    def __iter__(self): return iter(list(self._data))
    def __len__(self): return len(self._data)
    def __eq__(self, o): return dict(self.items()) == (dict(o.items()) if hasattr(o, "items") else o)
    def __repr__(self): return "environ({" + ", ".join(f"{k!r}: {v!r}" for k, v in self._data.items()) + "})"
    def __or__(self, o): return {**self._data, **o}
    def __ror__(self, o): return {**o, **self._data}

    def __ior__(self, o):
        self.update(o)
        return self

    def get(self, k, default=None): return self._data.get(self._key(k), default)
    def keys(self): return self._data.keys()
    def values(self): return self._data.values()
    def items(self): return self._data.items()
    def copy(self): return dict(self._data)
    def clear(self): self._data.clear()

    def setdefault(self, k, v):
        if k not in self:
            self[k] = v
        return self[k]

    def pop(self, k, *default):
        if k in self:
            v = self[k]
            del self[k]
            return v
        if default:
            return default[0]
        raise KeyError(k)

    def popitem(self):
        k, v = next(iter(self._data.items()))
        del self._data[k]
        return k, v

    def update(self, other=(), **kw):
        for k, v in (other.items() if hasattr(other, "items") else other):
            self[k] = v
        for k, v in kw.items():
            self[k] = v


environ = _Environ(_os.environ)


def getenv(key, default=None):
    return environ.get(key, default)


def putenv(key, value):
    environ[key] = value


def listdir(path=None):
    p = "." if path is None else fspath(path)
    return [fsencode(x) for x in _os.listdir(p)] if isinstance(p, bytes) else _os.listdir(p)


def remove(path, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    _os.remove(fspath(path))


unlink = remove


def rmdir(path, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    _os.rmdir(fspath(path))


def mkdir(path, mode=0o777, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    _os.mkdir(fspath(path), mode)


def makedirs(name, mode=0o777, exist_ok=False):
    head, tail = path.split(name)
    if not tail:
        head, tail = path.split(head)
    if head and tail and not path.exists(head):
        try:
            makedirs(head, exist_ok=exist_ok)
        except FileExistsError:             # another program was faster
            pass
        if tail == curdir:                  # xxx/newdir/. exists if xxx/newdir exists
            return
    try:
        mkdir(name, mode)
    except OSError:                         # EEXIST is not the only answer for a folder that exists
        if not exist_ok or not path.isdir(name):
            raise


def rename(src, dst, *, src_dir_fd=None, dst_dir_fd=None):
    _no_dir_fds("rename", src_dir_fd, dst_dir_fd)
    _os.rename(fspath(src), fspath(dst), False)


def replace(src, dst, *, src_dir_fd=None, dst_dir_fd=None):
    _no_dir_fds("replace", src_dir_fd, dst_dir_fd)
    _os.rename(fspath(src), fspath(dst), True)


def chmod(path, mode, *, dir_fd=None, follow_symlinks=name != "nt"):
    _no_dir_fd(dir_fd)
    if isinstance(path, int):
        _os.fd_chmod(path, mode)
    elif not _os.chmod(fspath(path), mode, bool(follow_symlinks)):
        _unavailable("chmod", "follow_symlinks")


def fchmod(fd, mode): _os.fd_chmod(fd, mode)
def device_encoding(fd): return _os.device_encoding(fd)
def get_blocking(fd, /): return _os.get_blocking(fd)
def set_blocking(fd, blocking, /): _os.set_blocking(fd, blocking)
def waitpid(pid, options, /): return _os.waitpid(pid, options)


def utime(path, times=None, *, ns=None, dir_fd=None, follow_symlinks=True):
    _no_dir_fd(dir_fd)
    if name == "nt" and not follow_symlinks:
        _unavailable("utime", "follow_symlinks")
    if times is not None and ns is not None:
        raise ValueError("utime: you may specify either 'times' or 'ns' but not both")
    if times is not None:
        if not isinstance(times, tuple) or len(times) != 2:
            raise TypeError("utime: 'times' must be either a tuple of two ints or None")
        ns = [_ns(t) for t in times]
    elif ns is not None:
        if not isinstance(ns, tuple) or len(ns) != 2:
            raise TypeError("utime: 'ns' must be a tuple of two ints")
    _os.utime(path if type(path) is int else fspath(path), *(ns or (None, None)), follow_symlinks)


def _ns(t):
    if isinstance(t, float):
        whole = t // 1
        return int(whole) * 1_000_000_000 + int((t - whole) * 1e9)
    return _index(t) * 1_000_000_000


def _index(x):
    f = getattr(type(x), "__index__", None)
    if f is None:
        raise TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer")
    return f(x)


def symlink(src, dst, target_is_directory=False, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    _os.symlink(fspath(src), fspath(dst), target_is_directory)


def link(src, dst, *, src_dir_fd=None, dst_dir_fd=None, follow_symlinks=True):
    _no_dir_fds("link", src_dir_fd, dst_dir_fd)
    _os.link(fspath(src), fspath(dst))


def truncate(path, length):
    if isinstance(path, int):
        ftruncate(path, length)
    else:
        _os.truncate(fspath(path), length)


times_result = _structseq.make("times_result", name, "user system children_user children_system elapsed")


def times():
    import _time
    return times_result((_time.process_time(), 0.0, 0.0, 0.0, 0.0 if name == "nt" else _time.monotonic()))


def readlink(path, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    p = fspath(path)
    return fsencode(_os.readlink(p)) if isinstance(p, bytes) else _os.readlink(p)


EX_OK = 0


def strerror(code, /): return _os.strerror(code)
def getppid(): return _os.getppid()
def getlogin(): return _os.getlogin()
def getcwdb(): return fsencode(getcwd())
def umask(mask, /): return _os.umask(mask)
def abort(): _os.abort()
def kill(pid, sig, /): _os.kill(pid, sig)


def unsetenv(key, /):
    if key in environ:
        del environ[key]


def waitstatus_to_exitcode(status):
    if name == "nt":
        return status >> 8
    if status & 255 == 127:
        raise ValueError(f"process stopped by delivery of signal {status >> 8 & 255}")
    return -(status & 127) if status & 127 else status >> 8 & 255


if sys.platform != "win32":
    WNOHANG, WUNTRACED, WCONTINUED = 1, 2, 8
    sysconf_names = {"SC_ARG_MAX": 0, "SC_CHILD_MAX": 1, "SC_CLK_TCK": 2, "SC_NGROUPS_MAX": 3, "SC_OPEN_MAX": 4, "SC_PAGE_SIZE": 30, "SC_PAGESIZE": 30, "SC_SEM_NSEMS_MAX": 32, "SC_IOV_MAX": 60,
                     "SC_NPROCESSORS_CONF": 83, "SC_NPROCESSORS_ONLN": 84, "SC_PHYS_PAGES": 85, "SC_AVPHYS_PAGES": 86, "SC_GETPW_R_SIZE_MAX": 70, "SC_HOST_NAME_MAX": 180}

    def sysconf(name, /):
        if isinstance(name, str):
            if name not in sysconf_names:
                raise ValueError("unrecognized configuration name")
            name = sysconf_names[name]
        return _os.sysconf(name)

    def chown(path, uid, gid, *, dir_fd=None, follow_symlinks=True):
        _no_dir_fd(dir_fd)
        _os.chown(fspath(path), uid, gid, follow_symlinks)
    def lchown(path, uid, gid): _os.chown(fspath(path), uid, gid, False)
    def mkfifo(path, mode=0o666, *, dir_fd=None):
        _no_dir_fd(dir_fd)
        _os.mkfifo(fspath(path), mode)

    def wait(): return _os.waitpid(-1, 0)

    _at_fork = [], [], []

    def register_at_fork(*, before=None, after_in_child=None, after_in_parent=None):
        if before is after_in_child is after_in_parent is None:
            raise TypeError("At least one argument is required.")
        for fs, f in zip(_at_fork, (before, after_in_child, after_in_parent)):
            if f is not None:
                if not callable(f):
                    raise TypeError(f"'{type(f).__name__}' object is not callable")
                fs.append(f)

    def fork():
        def run(fs):
            for f in fs:
                try:
                    f()
                except BaseException as e:
                    sys.unraisablehook(_Unraisable(e, f))
        run(reversed(_at_fork[0]))
        try:
            pid = _os.fork()
        except OSError:
            run(_at_fork[2])
            raise
        run(_at_fork[1 if pid == 0 else 2])
        return pid

    class _Unraisable:
        def __init__(self, e, f): self.exc_type, self.exc_value, self.exc_traceback, self.err_msg, self.object = type(e), e, e.__traceback__, None, f

    def WIFEXITED(status): return status & 127 == 0
    def WEXITSTATUS(status): return status >> 8 & 255
    def WIFSIGNALED(status): return 0 < status & 127 < 127
    def WTERMSIG(status): return status & 127
    def WCOREDUMP(status, /): return status & 128 != 0
    def WIFSTOPPED(status): return status & 255 == 127
    def WSTOPSIG(status): return status >> 8 & 255
    def WIFCONTINUED(status): return status == 0xFFFF
    def getuid(): return _os.ids()[0]
    def geteuid(): return _os.ids()[1]
    def getgid(): return _os.ids()[2]
    def getegid(): return _os.ids()[3]
    def getpgrp(): return _os.ids()[4]
    def getpgid(pid): return _os.getpgid(pid)
    def getsid(pid, /): return _os.getsid(pid)
    def setsid(): _os.setsid()
    def setpgid(pid, pgrp, /): _os.setpgid(pid, pgrp)
    def setpgrp(): _os.setpgid(0, 0)
    def killpg(pgid, signal, /): _os.killpg(pgid, signal)


    def uname(): return uname_result(_os.uname())
    def statvfs(path): return statvfs_result(_os.statvfs(path if isinstance(path, int) else fspath(path)))


uname_result = _structseq.make("uname_result", "nt" if sys.platform == "win32" else "posix", "sysname nodename release version machine")
statvfs_result = _structseq.make("statvfs_result", "os", "f_bsize f_frsize f_blocks f_bfree f_bavail f_files f_ffree f_favail f_flag f_namemax", "f_fsid")
TMP_MAX = 2147483647 if sys.platform == "win32" else 238328


def renames(old, new):
    head, tail = path.split(new)
    if head and tail and not path.exists(head):
        makedirs(head)
    rename(old, new)
    head, tail = path.split(old)
    if head and tail:
        try:
            removedirs(head)
        except OSError:
            pass


if sys.platform == "win32":
    def lchmod(path, mode): _os.chmod(fspath(path), mode, False)
    def listdrives(): return _os.drives()
    def listvolumes(): return _os.volumes()
    def listmounts(volume): return _os.mounts(fspath(volume))

    class _AddedDllDirectory:
        def __init__(self, path, cookie, remove_dll_directory): self.path, self._cookie, self._remove_dll_directory = path, cookie, remove_dll_directory

        def close(self):
            self._remove_dll_directory(self._cookie)
            self.path = None

        def __enter__(self): return self
        def __exit__(self, *args): self.close()
        def __repr__(self): return f"<AddedDllDirectory({self.path!r})>" if self.path else "<AddedDllDirectory()>"

    def add_dll_directory(path): return _AddedDllDirectory(path, _os.add_dll(fspath(path)), _os.remove_dll)

    def startfile(filepath, operation="", *_): _os.startfile(fspath(filepath), operation)


def getpid():
    return _os.getpid()


process_cpu_count = cpu_count
_open = open


def open(path, flags, mode=0o777, *, dir_fd=None):
    _no_dir_fd(dir_fd)
    return _os.fd_open(fspath(path), flags, mode)
def fdopen(fd, mode="r", buffering=-1, encoding=None, *args, **kwargs):
    if not isinstance(fd, int):
        raise TypeError(f"invalid fd type ({type(fd)}, expected integer)")
    return _open(fd, mode, buffering, encoding, *args, **kwargs)
def read(fd, length, /): return _os.fd_read(fd, length)
def write(fd, data, /): return _os.fd_write(fd, data)
def close(fd): _os.fd_close(fd)
def pipe(): return _os.fd_pipe()
def dup(fd, /): return _os.fd_dup(fd)
def dup2(fd, fd2, inheritable=True): return _os.fd_dup2(fd, fd2)
def get_inheritable(fd, /): return _os.get_inheritable(fd)
def set_inheritable(fd, inheritable, /): _os.set_inheritable(fd, inheritable)


def closerange(low, high, /):
    for fd in range(low, high):
        try:
            _os.fd_close(fd)
        except OSError:
            pass


def isatty(fd, /): return _os.fd_isatty(fd)
def lseek(fd, position, whence, /): return _os.fd_seek(fd, position, whence)
def fsync(fd): _os.fd_sync(fd if type(fd) is int else fd.fileno())
def ftruncate(fd, length, /): _os.fd_truncate(fd, length)
def fstat(fd): return _structseq.fast(stat_result, _os.stat(fd, True), 10)


def popen(cmd, mode="r", buffering=-1):
    import subprocess
    if not isinstance(cmd, str):
        raise TypeError(f"invalid cmd type ({type(cmd)}, expected string)")
    if mode not in ("r", "w"):
        raise ValueError(f"invalid mode {mode!r}")
    if mode == "r":
        p = subprocess.Popen(cmd, shell=True, text=True, stdout=subprocess.PIPE, bufsize=buffering)
        return _Popened(p.stdout, p)
    p = subprocess.Popen(cmd, shell=True, text=True, stdin=subprocess.PIPE, bufsize=buffering)
    return _Popened(p.stdin, p)


class _Popened:
    """The stream of os.popen: closing it waits for the command."""

    def __init__(self, stream, proc): self._stream, self._proc = stream, proc

    def close(self):
        self._stream.close()
        r = self._proc.wait()
        return None if r == 0 else r if name == "nt" else r << 8

    def __enter__(self): return self
    def __exit__(self, *a): self.close()
    def __getattr__(self, k): return getattr(self._stream, k)
    def __iter__(self): return iter(self._stream)


def system(command):
    sys.stdout.flush()
    return _os.system(command)


def urandom(n):
    return _os.urandom(n)


def _once(file, args):
    """[sys.executable, sys.argv[0], ...] is how a program starts itself again: here both are the same file, given once."""
    if len(args) > 1 and isinstance(args[1], (str, PathLike)) and isinstance(file, (str, PathLike)):
        me = path.normcase(sys.executable)
        script = fspath(args[1])
        if path.normcase(path.abspath(file)) == me and script and (script == sys.argv[0] or path.normcase(path.abspath(script)) == me):
            return [args[0], *args[2:]]
    return args


def _start(what, mode, file, args, env, say=False):
    if not isinstance(args, (list, tuple)):
        raise TypeError(f"{what}() arg 2 must be a tuple or list")
    if not args:
        raise ValueError(f"{what}() arg 2 must not be empty")
    args = [fsdecode(x) for x in args]
    if not args[0]:
        raise ValueError(f"{what}() arg 2 first element cannot be empty")
    file = fsdecode(file)
    return _os.start(mode, file, _once(file, args), [f"{fsdecode(k)}={fsdecode(v)}" for k, v in env.items()], say)


def execv(path, argv, /): _start("execv", -1, path, argv, environ)
def execve(path, argv, env): _start("execve", -1, path, argv, env, True)
def execl(file, *args): execv(file, args)
def execle(file, *args): execve(file, args[:-1], args[-1])
def execlp(file, *args): execvp(file, args)
def execlpe(file, *args): execvpe(file, args[:-1], args[-1])
def execvp(file, args): execvpe(file, args, environ)


def execvpe(file, args, env):
    file = fsdecode(file)
    if path.dirname(file):
        execve(file, args, env)
        return
    saved = None
    for folder in get_exec_path(env):
        try:
            execve(path.join(folder, file), args, env)
        except (FileNotFoundError, NotADirectoryError) as e:
            last = e
        except OSError as e:
            last, saved = e, saved or e
    raise saved or last


P_WAIT, P_NOWAIT, P_NOWAITO = 0, 1, 3 if sys.platform == "win32" else 1
if sys.platform == "win32":
    P_OVERLAY, P_DETACH = 2, 4

    def get_handle_inheritable(handle, /): return _os.get_handle_inheritable(handle)
    def set_handle_inheritable(handle, inheritable, /): _os.set_handle_inheritable(handle, inheritable)


def spawnv(mode, path, argv, /): return _start("spawnv", mode, path, argv, environ)
def spawnve(mode, path, argv, env, /): return _start("spawnve", mode, path, argv, env)
def spawnl(mode, file, *args): return spawnv(mode, file, args)
def spawnle(mode, file, *args): return spawnve(mode, file, args[:-1], args[-1])


def _exit(status):
    _os._exit(status)


def removedirs(name):
    rmdir(name)
    head, tail = path.split(name)
    while head and tail:
        try:
            rmdir(head)
        except OSError:
            break
        head, tail = path.split(head)


class DirEntry:
    def __init__(self, base, name):
        self.name, self.path = name, path.join(base, name)

    def is_dir(self, *, follow_symlinks=True):
        return path.isdir(self.path) and (follow_symlinks or not self.is_symlink())

    def is_file(self, *, follow_symlinks=True):
        return path.isfile(self.path) and (follow_symlinks or not self.is_symlink())

    def is_symlink(self): return path.islink(self.path)
    def is_junction(self): return path.isjunction(self.path)
    def stat(self, *, follow_symlinks=True): return stat(self.path, follow_symlinks=follow_symlinks)
    def inode(self): return self.stat().st_ino
    def __fspath__(self): return self.path
    def __repr__(self): return f"<DirEntry {self.name!r}>"


class _Scan:
    def __init__(self, p):
        self._it = iter([DirEntry(p, n) for n in listdir(p)])

    def __iter__(self): return self
    def __next__(self): return next(self._it)
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def close(self): pass


def scandir(path="."):
    return _Scan(fspath(path))


_walk_symlinks_as_files = object()

def walk(top, topdown=True, onerror=None, followlinks=False):

    stack = [fspath(top)]
    islink, join = path.islink, path.join
    while stack:
        top = stack.pop()
        if isinstance(top, tuple):
            yield top
            continue

        dirs = []
        nondirs = []
        walk_dirs = []

        # We may not have read permission for top, in which case we can't
        # get a list of the files the directory contains.
        # We suppress the exception here, rather than blow up for a
        # minor reason when (say) a thousand readable directories are still
        # left to visit.
        try:
            scandir_it = scandir(top)
        except OSError as error:
            if onerror is not None:
                onerror(error)
            continue

        cont = False
        with scandir_it:
            while True:
                try:
                    try:
                        entry = next(scandir_it)
                    except StopIteration:
                        break
                except OSError as error:
                    if onerror is not None:
                        onerror(error)
                    cont = True
                    break

                try:
                    if followlinks is _walk_symlinks_as_files:
                        is_dir = entry.is_dir(follow_symlinks=False) and not entry.is_junction()
                    else:
                        is_dir = entry.is_dir()
                except OSError:
                    # If is_dir() raises an OSError, consider the entry not to
                    # be a directory, same behaviour as os.path.isdir().
                    is_dir = False

                if is_dir:
                    dirs.append(entry.name)
                else:
                    nondirs.append(entry.name)

                if not topdown and is_dir:
                    # Bottom-up: traverse into sub-directory, but exclude
                    # symlinks to directories if followlinks is False
                    if followlinks:
                        walk_into = True
                    else:
                        try:
                            is_symlink = entry.is_symlink()
                        except OSError:
                            # If is_symlink() raises an OSError, consider the
                            # entry not to be a symbolic link, same behaviour
                            # as os.path.islink().
                            is_symlink = False
                        walk_into = not is_symlink

                    if walk_into:
                        walk_dirs.append(entry.path)
        if cont:
            continue

        if topdown:
            # Yield before sub-directory traversal if going top down
            yield top, dirs, nondirs
            # Traverse into sub-directories
            for dirname in reversed(dirs):
                new_path = join(top, dirname)
                # bpo-23605: os.path.islink() is used instead of caching
                # entry.is_symlink() result during the loop on os.scandir() because
                # the caller can replace the directory entry during the "yield"
                # above.
                if followlinks or not islink(new_path):
                    stack.append(new_path)
        else:
            # Yield after sub-directory traversal if going bottom up
            stack.append((top, dirs, nondirs))
            # Traverse into sub-directories
            for new_path in reversed(walk_dirs):
                stack.append(new_path)


terminal_size = _structseq.make("terminal_size", "os", "columns lines")


def get_terminal_size(fd=1):
    c = _os.terminal_size()
    if c is None:
        raise OSError(25, "Inappropriate ioctl for device")
    return terminal_size(c)


def get_exec_path(env=None):
    return (environ if env is None else env).get("PATH", defpath).split(pathsep)


from . import path


supports_dir_fd = set()
if name == "nt":
    supports_effective_ids, supports_follow_symlinks, supports_fd = set(), {stat, chmod}, {stat, chmod, truncate}
else:
    supports_effective_ids, supports_follow_symlinks, supports_fd = {access}, {stat, access, chown, utime}, {stat, chmod, truncate, utime, statvfs}
