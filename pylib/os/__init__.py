import sys
import _viper
from _os import name, sep, linesep, getcwd, chdir, cpu_count
import _os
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
supports_follow_symlinks = supports_fd = supports_dir_fd = supports_effective_ids = set()
supports_bytes_environ = False


class PathLike:
    __abstract__ = True

    @classmethod
    def register(cls, sub):
        _viper.register(cls, sub)
        return sub


def fspath(p):
    if isinstance(p, (str, bytes)):
        return p
    f = getattr(type(p), "__fspath__", None)
    if f is None:
        raise TypeError("expected str, bytes or os.PathLike object, not " + type(p).__name__)
    return f(p)


def fsdecode(p):
    p = fspath(p)
    return p.decode("utf-8") if isinstance(p, bytes) else p


def fsencode(p):
    p = fspath(p)
    return p if isinstance(p, bytes) else p.encode("utf-8")


class stat_result:
    def __init__(self, t):
        self._t = t
        (self.st_mode, self.st_ino, self.st_dev, self.st_nlink, self.st_uid, self.st_gid, self.st_size,
         self.st_atime, self.st_mtime, self.st_ctime) = t
        self.st_mtime_ns, self.st_atime_ns, self.st_ctime_ns = [int(x * 1e9) for x in (t[8], t[7], t[9])]
        self.st_file_attributes = self.st_reparse_tag = 0
        self.st_birthtime = self.st_ctime

    def __getitem__(self, i):
        return int(self._t[i])

    def __len__(self):
        return 10

    def __repr__(self):
        n = ("mode", "ino", "dev", "nlink", "uid", "gid", "size", "atime", "mtime", "ctime")
        return "os.stat_result(" + ", ".join([f"st_{a}={int(b)}" for a, b in zip(n, self._t)]) + ")"


def stat(path, *, dir_fd=None, follow_symlinks=True):
    if type(path) is int:
        return fstat(path)
    return stat_result(_os.stat(fspath(path), follow_symlinks))


def lstat(path, *, dir_fd=None):
    return stat(path, follow_symlinks=False)


def access(path, mode, **kw):
    try:
        st = stat(path)
    except OSError:
        return False
    return not (mode & W_OK) or bool(st.st_mode & 0o200)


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


def listdir(path="."):
    return _os.listdir(fspath(path))


def remove(path, *, dir_fd=None):
    _os.remove(fspath(path))


unlink = remove


def rmdir(path, *, dir_fd=None):
    _os.rmdir(fspath(path))


def mkdir(path, mode=0o777, *, dir_fd=None):
    _os.mkdir(fspath(path))


def makedirs(name, mode=0o777, exist_ok=False):
    _os.makedirs(fspath(name), exist_ok=exist_ok)


def rename(src, dst, **kw):
    src, dst = fspath(src), fspath(dst)
    if name == "nt" and path.exists(dst):
        raise FileExistsError(17, "Cannot create a file when that file already exists", src)
    _os.rename(src, dst)


def replace(src, dst, **kw):
    _os.rename(fspath(src), fspath(dst))


def chmod(path, mode, **kw):
    _os.chmod(fspath(path), mode)


def utime(path, times=None, **kw):
    _os.utime(fspath(path), None if times is None else times[1])


def symlink(src, dst, target_is_directory=False, **kw):
    _os.symlink(fspath(src), fspath(dst), target_is_directory)


def link(src, dst, **kw): _os.link(fspath(src), fspath(dst))


def truncate(path, length):
    if isinstance(path, int):
        ftruncate(path, length)
    else:
        _os.truncate(fspath(path), length)


def times():
    global times_result
    import _time
    if "times_result" not in globals():
        from collections import namedtuple
        times_result = namedtuple("times_result", "user system children_user children_system elapsed", module=name)
    t = _time.process_time()
    return times_result(t, 0.0, 0.0, 0.0, 0.0 if name == "nt" else _time.monotonic())


def readlink(path, **kw):
    return _os.readlink(fspath(path))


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
    return -(status & 127) if status & 127 else status >> 8 & 255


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
    def startfile(filepath, operation="", *_): _os.startfile(fspath(filepath), operation)


def getpid():
    return _os.getpid()


process_cpu_count = cpu_count
_open = open


def open(path, flags, mode=0o777, *, dir_fd=None): return _os.fd_open(fspath(path), flags, mode)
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
def fstat(fd): return stat_result(_os.fd_stat(fd))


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
    def is_junction(self): return False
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


def walk(top, topdown=True, onerror=None, followlinks=False):
    top = fspath(top)
    dirs, files = [], []
    try:
        entries = list(scandir(top))
    except OSError as e:
        if onerror is not None:
            onerror(e)
        return
    for e in entries:
        (dirs if e.is_dir() else files).append(e.name)
    if topdown:
        yield top, dirs, files
    for d in dirs:
        p = path.join(top, d)
        if followlinks or not path.islink(p):
            yield from walk(p, topdown, onerror, followlinks)
    if not topdown:
        yield top, dirs, files


class terminal_size(tuple):
    columns = property(lambda s: s[0])
    lines = property(lambda s: s[1])

    def __repr__(self):
        return f"os.terminal_size(columns={self[0]}, lines={self[1]})"


def get_terminal_size(fd=1):
    c = _os.terminal_size()
    if c is None:
        raise OSError(25, "Inappropriate ioctl for device")
    return terminal_size(c)


def get_exec_path(env=None):
    return environ.get("PATH", defpath).split(pathsep)


from . import path
