import abc
import sys
import _structseq
import _viper
from _os import name, sep, linesep, getcwd, cpu_count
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


def _at(fd, p, f, who=None):
    """f(path) for a path that starts from the directory open as `fd`: Linux shows it as /proc/self/fd/N."""
    if sys.platform == "win32":
        return _no_dir_fd(fd)
    if not hasattr(type(fd), "__index__"):
        raise TypeError(f"argument should be integer or None, not {type(fd).__name__}")
    if isinstance(p, int):
        raise ValueError(f"{who}: can't specify dir_fd without matching path")
    p = fspath(p)
    try:
        fstat(fd)                                       # a wrong descriptor is another error
        return f(_below(fd, p))
    except OSError as e:
        e.filename = p
        raise


def _below(fd, p):
    if fd is None or p[:1] in ("/", b"/"):
        return p
    base = f"/proc/self/fd/{fd.__index__()}/"
    return fsencode(base) + p if isinstance(p, bytes) else base + p


def _at_both(who, a, b, src, dst, f):
    if sys.platform == "win32":
        return _no_dir_fds(who, a, b)
    src, dst = fspath(src), fspath(dst)
    try:
        for fd in (a, b):
            if fd is not None:
                fstat(fd)
        return f(_below(a, src), _below(b, dst))
    except OSError as e:
        e.filename, e.filename2 = src, dst
        raise


def _path_of(who, p, more=(), arg="path"):
    """os.fspath() with the errors of the functions of os; more: what else they take."""
    if type(p) is not str:
        if not isinstance(p, (str, bytes)) and not hasattr(type(p), "__fspath__"):
            kinds = ["string", "bytes", "os.PathLike", *more]
            raise TypeError(f"{who}: {arg} should be {', '.join(kinds[:-1])} or {kinds[-1]}, not {type(p).__name__}")
        p = fspath(p)
    if (b"\0" if isinstance(p, bytes) else "\0") in p:
        raise ValueError(f"{who}: embedded null character in {arg}")
    return p


_FD = ("integer",)
_FD_POSIX = _FD if name != "nt" else ()


def _unavailable(who, what): raise NotImplementedError(f"{who}: {what} unavailable on this platform")


def stat(path, *, dir_fd=None, follow_symlinks=True):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: stat(p, follow_symlinks=follow_symlinks), "stat")
    if type(path) is int and not follow_symlinks:
        raise ValueError("stat: cannot use fd and follow_symlinks together")
    if type(path) is int:
        return fstat(path)
    return _structseq.fast(stat_result, _os.stat(_path_of("stat", path, _FD), follow_symlinks), 10)


def lstat(path, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: lstat(p))
    return _structseq.fast(stat_result, _os.stat(_path_of("lstat", path), False), 10)


def access(path, mode, *, dir_fd=None, effective_ids=False, follow_symlinks=True):
    path = _path_of("access", path)
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: access(p, mode, effective_ids=effective_ids, follow_symlinks=follow_symlinks))
    if name == "nt":
        if not follow_symlinks:
            _unavailable("access", "follow_symlinks")
        if effective_ids:
            _unavailable("access", "effective_ids")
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
    if sys.platform != "win32" and isinstance(path, int):
        fstat(path)
        try:
            return listdir(f"/proc/self/fd/{path}/")
        except OSError as e:
            e.filename = path
            raise
    p = "." if path is None else _path_of("listdir", path, (*_FD_POSIX, "None"))
    return [fsencode(x) for x in _os.listdir(p)] if isinstance(p, bytes) else _os.listdir(p)


def remove(path, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: remove(p))
    _os.remove(_path_of("remove", path))


def unlink(path, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: unlink(p))
    _os.remove(_path_of("unlink", path))


def chdir(path): _os.chdir(_path_of("chdir", path))


def rmdir(path, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: rmdir(p))
    _os.rmdir(_path_of("rmdir", path))


def mkdir(path, mode=0o777, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: mkdir(p, mode))
    _os.mkdir(_path_of("mkdir", path), mode)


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
    if src_dir_fd is not None or dst_dir_fd is not None:
        return _at_both("rename", src_dir_fd, dst_dir_fd, src, dst, rename)
    _os.rename(_path_of("rename", src, arg="src"), _path_of("rename", dst, arg="dst"), False)


def replace(src, dst, *, src_dir_fd=None, dst_dir_fd=None):
    if src_dir_fd is not None or dst_dir_fd is not None:
        return _at_both("replace", src_dir_fd, dst_dir_fd, src, dst, replace)
    _os.rename(_path_of("replace", src, arg="src"), _path_of("replace", dst, arg="dst"), True)


def chmod(path, mode, *, dir_fd=None, follow_symlinks=name != "nt"):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: chmod(p, mode, follow_symlinks=follow_symlinks))
    if isinstance(path, int):
        _os.fd_chmod(path, mode)
    elif not _os.chmod(_path_of("chmod", path, _FD), mode, bool(follow_symlinks)):
        _unavailable("chmod", "follow_symlinks")


def fchmod(fd, mode): _os.fd_chmod(fd, mode)
def device_encoding(fd): return _os.device_encoding(fd)
def get_blocking(fd, /): return _os.get_blocking(fd)
def set_blocking(fd, blocking, /): _os.set_blocking(fd, blocking)
def waitpid(pid, options, /): return _os.waitpid(pid, options)


def utime(path, times=None, *, ns=None, dir_fd=None, follow_symlinks=True):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: utime(p, times, ns=ns, follow_symlinks=follow_symlinks))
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
    _os.utime(path if type(path) is int else _path_of("utime", path, _FD_POSIX), *(ns or (None, None)), follow_symlinks)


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
    if dir_fd is not None:
        return _at_both("symlink", None, dir_fd, src, dst, symlink) if sys.platform != "win32" else _no_dir_fd(dir_fd)
    _os.symlink(_path_of("symlink", src, arg="src"), _path_of("symlink", dst, arg="dst"), target_is_directory)


def link(src, dst, *, src_dir_fd=None, dst_dir_fd=None, follow_symlinks=True):
    if src_dir_fd is not None or dst_dir_fd is not None:
        return _at_both("link", src_dir_fd, dst_dir_fd, src, dst, lambda a, b: link(a, b, follow_symlinks=follow_symlinks))
    _os.link(_path_of("link", src, arg="src"), _path_of("link", dst, arg="dst"))


def truncate(path, length):
    if isinstance(path, int):
        ftruncate(path, length)
    else:
        _os.truncate(_path_of("truncate", path, _FD), length)


times_result = _structseq.make("times_result", name, "user system children_user children_system elapsed")


def times():
    import _time
    return times_result((_time.process_time(), 0.0, 0.0, 0.0, 0.0 if name == "nt" else _time.monotonic()))


def readlink(path, *, dir_fd=None):
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: readlink(p))
    p = _path_of("readlink", path)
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

    def chown(path, uid, gid, *, dir_fd=None, follow_symlinks=True):
        if dir_fd is not None:
            return _at(dir_fd, path, lambda p: chown(p, uid, gid, follow_symlinks=follow_symlinks))
        if isinstance(path, int):
            return fchown(path, uid, gid)
        _os.chown(_path_of("chown", path, _FD), uid, gid, follow_symlinks)
    def lchown(path, uid, gid): _os.chown(_path_of("lchown", path), uid, gid, False)
    def mkfifo(path, mode=0o666, *, dir_fd=None):
        if dir_fd is not None:
            return _at(dir_fd, path, lambda p: mkfifo(p, mode))
        _os.mkfifo(_path_of("mkfifo", path), mode)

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
    def lchmod(path, mode): _os.chmod(_path_of("lchmod", path), mode, False)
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
    if dir_fd is not None:
        return _at(dir_fd, path, lambda p: open(p, flags, mode))
    return _os.fd_open(_path_of("open", path), flags, mode)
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
        self._real = self.path

    def is_dir(self, *, follow_symlinks=True):
        return path.isdir(self._real) and (follow_symlinks or not self.is_symlink())

    def is_file(self, *, follow_symlinks=True):
        return path.isfile(self._real) and (follow_symlinks or not self.is_symlink())

    def is_symlink(self): return path.islink(self._real)
    def is_junction(self): return path.isjunction(self._real)
    def stat(self, *, follow_symlinks=True): return stat(self._real, follow_symlinks=follow_symlinks)
    def inode(self): return self.stat().st_ino
    def __fspath__(self): return self.path
    def __repr__(self): return f"<DirEntry {self.name!r}>"


def _entry_at(fd, name):
    e = DirEntry("", name)
    e._real = _below(fd, name)
    return e


class _Scan:
    def __init__(self, p):
        self._it = iter([DirEntry(p, n) for n in listdir(p)] if p else ())

    def __iter__(self): return self
    def __next__(self): return next(self._it)
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def close(self): pass


def scandir(path="."):
    if sys.platform != "win32" and isinstance(path, int):
        r = _Scan([])
        r._it = iter([_entry_at(path, n) for n in listdir(path)])
        return r
    return _Scan("." if path is None else _path_of("scandir", path, (*_FD_POSIX, "None")))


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
    if sys.platform != "win32":
        rows, columns = _unix.get_winsize(fd)
        return terminal_size((columns, rows))
    c = _os.terminal_size()
    if c is None:
        raise OSError(25, "Inappropriate ioctl for device")
    return terminal_size(c)


def get_exec_path(env=None):
    return (environ if env is None else env).get("PATH", defpath).split(pathsep)


from . import path


if sys.platform != "win32":
    import _unix
    from _fildes import fildes as _fildes

    _host_constants_ = "posix"
    class sched_param(_structseq.make("sched_param", "posix", "sched_priority")):
        def __new__(cls, sched_priority): return super().__new__(cls, (sched_priority,))
        def __reduce__(self): return sched_param, (self.sched_priority,)
    sched_param.__module__, sched_param.__qualname__ = "posix", "sched_param"
    waitid_result = _structseq.make("waitid_result", "posix", "si_pid si_uid si_signo si_status si_code")

    def _wide(x): return -1 if x is None else x
    def _where(p): return fspath(p) if not isinstance(p, int) else p
    def _named(name, names):
        if isinstance(name, int):
            return name
        if not isinstance(name, str):
            raise TypeError("configuration names must be strings or integers")
        if name not in names:
            raise ValueError("unrecognized configuration name")
        return names[name]

    def getgroups(): return _unix.getgroups()
    def setgroups(groups, /): _unix.setgroups(groups)
    def initgroups(username, gid, /): _unix.initgroups(username, gid)
    def getgrouplist(user, group, /): return _unix.getgrouplist(user, group)
    def setuid(uid, /): _unix.setuid(uid)
    def seteuid(euid, /): _unix.seteuid(euid)
    def setgid(gid, /): _unix.setgid(gid)
    def setegid(egid, /): _unix.setegid(egid)
    def setreuid(ruid, euid, /): _unix.setreuid(ruid, euid)
    def setregid(rgid, egid, /): _unix.setregid(rgid, egid)
    def nice(increment, /): return _unix.nice(increment)
    def getpriority(which, who): return _unix.getpriority(which, who)
    def setpriority(which, who, priority): _unix.setpriority(which, who, priority)
    def getloadavg(): return _unix.getloadavg()

    def fchdir(fd): _unix.fchdir(_fildes(fd))

    def chdir(path):
        if isinstance(path, int):
            return fchdir(path)
        _os.chdir(_path_of("chdir", path, _FD))

    def fchown(fd, uid, gid): _unix.fchown(fd, uid, gid)
    def fdatasync(fd): _unix.fdatasync(_fildes(fd))
    def sync(): _unix.sync()
    def chroot(path): _unix.chroot(fspath(path))
    def fstatvfs(fd, /): return statvfs(fd)
    def fpathconf(fd, name, /): return _unix.fpathconf(_fildes(fd), _named(name, pathconf_names))
    def pathconf(path, name): return _unix.fpathconf(path, _named(name, pathconf_names)) if isinstance(path, int) else _unix.pathconf(fspath(path), _named(name, pathconf_names))
    def confstr(name, /): return _unix.confstr(_named(name, confstr_names))
    def sysconf(name, /): return _os.sysconf(_named(name, sysconf_names))
    def pread(fd, length, offset, /): return _unix.pread(fd, length, offset)
    def pwrite(fd, buffer, offset, /): return _unix.pwrite(fd, buffer, offset)

    def _fill(buffers, data):
        """Puts what was read in one buffer after the other."""
        at = 0
        for b in buffers:
            m = memoryview(b).cast("B")
            part = data[at:at + len(m)]
            m[:len(part)] = part
            at += len(part)
        return len(data)

    def _room(buffers):
        if not hasattr(type(buffers), "__getitem__"):
            raise TypeError("readv() arg 2 must be a sequence")
        return sum([memoryview(b).nbytes for b in buffers])

    def _joined(buffers, who):
        if not hasattr(type(buffers), "__getitem__"):
            raise TypeError(f"{who}() arg 2 must be a sequence")
        return b"".join([bytes(memoryview(b)) for b in buffers])

    def readv(fd, buffers, /): return _fill(buffers, read(fd, _room(buffers)))
    def writev(fd, buffers, /): return write(fd, _joined(buffers, "writev"))
    def preadv(fd, buffers, offset, flags=0, /): return _fill(buffers, pread(fd, _room(buffers), offset))
    def pwritev(fd, buffers, offset, flags=0, /): return pwrite(fd, _joined(buffers, "pwritev"), offset)
    def lockf(fd, command, length, /): _unix.file_lockf(fd, command, length)
    def posix_fadvise(fd, offset, length, advice, /): _unix.posix_fadvise(fd, offset, length, advice)
    def posix_fallocate(fd, offset, length, /): _unix.posix_fallocate(fd, offset, length)

    def mknod(path, mode=0o600, device=0, *, dir_fd=None):
        if dir_fd is not None:
            return _at(dir_fd, path, lambda p: mknod(p, mode, device))
        _unix.mknod(fspath(path), mode, device)

    def major(device, /): return _unix.major(device)
    def minor(device, /): return _unix.minor(device)
    def makedev(major, minor, /): return _unix.makedev(major, minor)
    def pipe2(flags, /): return _unix.pipe2(flags)

    def openpty(): return _unix.openpty()
    def login_tty(fd, /): _unix.login_tty(_fildes(fd))
    def posix_openpt(oflag, /): return _unix.posix_openpt(oflag)
    def grantpt(fd, /): _unix.grantpt(_fildes(fd))
    def unlockpt(fd, /): _unix.unlockpt(_fildes(fd))
    def ptsname(fd, /): return fsdecode(_unix.ptsname(_fildes(fd)))
    def ttyname(fd, /): return fsdecode(_unix.ttyname(fd))
    def ctermid(): return fsdecode(_unix.ctermid())
    def tcgetpgrp(fd, /): return _unix.tcgetpgrp(fd)
    def tcsetpgrp(fd, pgid, /): _unix.tcsetpgrp(fd, pgid)

    def forkpty():
        master, slave = _unix.openpty()
        pid = fork()
        if pid == 0:
            close(master)
            _unix.login_tty(slave)
            return 0, -1
        close(slave)
        return pid, master

    def wait4(pid, options):
        import resource
        p, status, usage = _unix.wait4(pid, options)
        return p, status, resource.struct_rusage(usage)

    def wait3(options): return wait4(-1, options)

    def _priority(p):
        if not isinstance(p, sched_param):
            raise TypeError("must have a sched_param object")
        return p.sched_priority

    def sched_yield(): _unix.sched_yield()
    def sched_get_priority_max(policy): return _unix.sched_get_priority_max(policy)
    def sched_get_priority_min(policy): return _unix.sched_get_priority_min(policy)
    def sched_getscheduler(pid, /): return _unix.sched_getscheduler(pid)
    def sched_setscheduler(pid, policy, param, /): _unix.sched_setscheduler(pid, policy, _priority(param))
    def sched_getparam(pid, /): return sched_param(_unix.sched_getparam(pid))
    def sched_setparam(pid, param, /): _unix.sched_setparam(pid, _priority(param))
    def sched_rr_get_interval(pid, /): return _unix.sched_rr_get_interval(pid)

    def _spawn(path, argv, env, search, file_actions=(), setpgroup=None, resetids=False, setsid=False, setsigmask=None, setsigdef=None, scheduler=None):
        who = "posix_spawnp" if search else "posix_spawn"
        if not isinstance(argv, (list, tuple)):
            raise TypeError(f"{who}: argv must be a tuple or list")
        if not argv:
            raise ValueError(f"{who}: argv must not be empty")
        if not argv[0]:
            raise ValueError(f"{who}: argv first element cannot be empty")
        if env is not None and not hasattr(env, "keys"):
            raise TypeError(f"{who}: environment must be a mapping object or None")
        actions = []
        for a in file_actions or ():
            if not isinstance(a, tuple) or not a:
                raise TypeError("Each file_actions element must be a non-empty tuple")
            if a[0] == POSIX_SPAWN_OPEN:
                if len(a) != 5:
                    raise TypeError("A open file_action tuple must have 5 elements")
                actions.append((0, a[1], fsencode(a[2]), a[3], a[4]))
            elif a[0] == POSIX_SPAWN_CLOSE:
                if len(a) != 2:
                    raise TypeError("A close file_action tuple must have 2 elements")
                actions.append((1, a[1]))
            elif a[0] == POSIX_SPAWN_DUP2:
                if len(a) != 3:
                    raise TypeError("A dup2 file_action tuple must have 3 elements")
                actions.append((2, a[1], a[2]))
            elif a[0] == globals().get("POSIX_SPAWN_CLOSEFROM"):
                if len(a) != 2:
                    raise TypeError("A closefrom file_action tuple must have 2 elements")
                actions.append((3, a[1]))
            else:
                raise TypeError("Unknown file_actions identifier")
        env = environ if env is None else env
        pairs = [fsencode(k) + b"=" + fsencode(v) for k, v in env.items()]
        if scheduler is not None:
            if not isinstance(scheduler, tuple) or len(scheduler) != 2:
                raise TypeError("A scheduler must be a tuple with two elements")
            scheduler = scheduler[0], _priority(scheduler[1])
        try:
            return _unix.posix_spawn(fsencode(path), [fsencode(x) for x in argv], pairs, actions, (setpgroup, resetids, setsid, setsigmask, setsigdef, scheduler), search)
        except OSError as e:
            e.filename = path
            raise

    def posix_spawn(path, argv, env, /, *, file_actions=(), setpgroup=None, resetids=False, setsid=False, setsigmask=None, setsigdef=None, scheduler=None):
        return _spawn(path, argv, env, False, file_actions, setpgroup, resetids, setsid, setsigmask, setsigdef, scheduler)

    def posix_spawnp(path, argv, env, /, *, file_actions=(), setpgroup=None, resetids=False, setsid=False, setsigmask=None, setsigdef=None, scheduler=None):
        return _spawn(path, argv, env, True, file_actions, setpgroup, resetids, setsid, setsigmask, setsigdef, scheduler)

if sys.platform == "linux":
    def waitid(idtype, id, options, /):
        t = _unix.waitid(idtype, id, options)
        return None if t is None else waitid_result(t)

    def setresuid(ruid, euid, suid, /): _unix.setresuid(ruid, euid, suid)
    def setresgid(rgid, egid, sgid, /): _unix.setresgid(rgid, egid, sgid)
    def getresuid(): return _unix.getresuid()
    def getresgid(): return _unix.getresgid()
    def sched_getaffinity(pid, /): return set(_unix.sched_getaffinity(pid))

    def sched_setaffinity(pid, mask, /):
        mask = list(mask)
        if any([x < 0 for x in mask]):
            raise ValueError("negative CPU number")
        _unix.sched_setaffinity(pid, mask)

    def process_cpu_count(): return len(sched_getaffinity(0)) or None
    def sendfile(out_fd, in_fd, offset, count): return _unix.sendfile(_fildes(out_fd), _fildes(in_fd), offset, count)

    def copy_file_range(src, dst, count, offset_src=None, offset_dst=None):
        if count < 0:
            raise ValueError("negative value for 'count' not allowed")
        return _unix.copy_file_range(src, dst, count, offset_src, offset_dst)

    def splice(src, dst, count, offset_src=None, offset_dst=None, flags=0):
        if count < 0:
            raise ValueError("negative value for 'count' not allowed")
        return _unix.splice(src, dst, count, offset_src, offset_dst, flags)

    def getrandom(size, flags=0): return _unix.getrandom(size, flags)
    def memfd_create(name, flags=MFD_CLOEXEC): return _unix.memfd_create(fsencode(name), flags)
    def eventfd(initval, flags=EFD_CLOEXEC): return _unix.eventfd(initval, flags)
    def eventfd_read(fd): return _unix.eventfd_read(_fildes(fd))
    def eventfd_write(fd, value): _unix.eventfd_write(_fildes(fd), value)
    def pidfd_open(pid, flags=0): return _unix.pidfd_open(pid, flags)

    def _xattr(f, path, *a):
        try:
            return f(*a)
        except OSError as e:
            e.filename = path
            raise

    def getxattr(path, attribute, *, follow_symlinks=True): return _xattr(_unix.getxattr, path, _where(path), fsencode(attribute), follow_symlinks)
    def setxattr(path, attribute, value, flags=0, *, follow_symlinks=True): _xattr(_unix.setxattr, path, _where(path), fsencode(attribute), value, flags, follow_symlinks)
    def removexattr(path, attribute, *, follow_symlinks=True): _xattr(_unix.removexattr, path, _where(path), fsencode(attribute), follow_symlinks)
    def listxattr(path=None, *, follow_symlinks=True): return [fsdecode(x) for x in _xattr(_unix.listxattr, path, _where("." if path is None else path), follow_symlinks).split(b"\0")[:-1]]


if name == "nt":
    supports_dir_fd = set()
    supports_effective_ids, supports_follow_symlinks, supports_fd = set(), {stat, chmod}, {stat, chmod, truncate}
else:
    supports_dir_fd = {access, chmod, chown, stat, utime, link, mkdir, mkfifo, mknod, open, readlink, rename, symlink, unlink, rmdir}
    supports_effective_ids, supports_follow_symlinks, supports_fd = {access}, {stat, access, chown, utime, link}, {stat, chdir, chmod, chown, listdir, scandir, truncate, utime, statvfs, pathconf}

    def fwalk(top=".", topdown=True, onerror=None, *, follow_symlinks=False, dir_fd=None):
        """walk() with the descriptor of each directory; safe when links change meanwhile."""
        top = fspath(top)
        yield from _fwalk(dir_fd, top, top, True, topdown, onerror, follow_symlinks)

    def _fwalk(dirfd, toppath, topname, isroot, topdown, onerror, follow_symlinks):
        import stat as st
        try:
            before = None if follow_symlinks else stat(topname, follow_symlinks=False, dir_fd=dirfd)
            topfd = open(topname, O_RDONLY | O_NONBLOCK, dir_fd=dirfd)
        except OSError as err:
            if isroot:
                raise
            if onerror is not None:
                onerror(err)
            return
        try:
            if before is not None and (isroot and not st.S_ISDIR(before.st_mode) or not path.samestat(before, stat(topfd))):
                return
            dirs, files = [], []
            for e in scandir(topfd):
                n = fsencode(e.name) if isinstance(toppath, bytes) else e.name
                (dirs if e.is_dir() else files).append(n)
            if topdown:
                yield toppath, dirs, files, topfd
            for n in list(dirs):
                yield from _fwalk(topfd, path.join(toppath, n), n, False, topdown, onerror, follow_symlinks)
            if not topdown:
                yield toppath, dirs, files, topfd
        finally:
            close(topfd)
