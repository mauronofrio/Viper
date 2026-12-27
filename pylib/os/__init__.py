import sys
import _viper
from _os import name, sep, linesep, environ, getcwd, chdir, cpu_count
import _os

curdir, pardir, extsep = ".", "..", "."
altsep, pathsep, devnull, defpath = ("/", ";", "nul", ".;C:\\bin") if name == "nt" else (None, ":", "/dev/null", "/bin:/usr/bin")
F_OK, X_OK, W_OK, R_OK = 0, 1, 2, 4
SEEK_SET, SEEK_CUR, SEEK_END = 0, 1, 2
O_RDONLY, O_WRONLY, O_RDWR = 0, 1, 2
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
    return stat_result(_os.stat(fspath(path), follow_symlinks))


def lstat(path, *, dir_fd=None):
    return stat(path, follow_symlinks=False)


def access(path, mode, **kw):
    try:
        st = stat(path)
    except OSError:
        return False
    return not (mode & W_OK) or bool(st.st_mode & 0o200)


def getenv(key, default=None):
    return environ.get(key.upper() if name == "nt" else key, default)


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


def readlink(path, **kw):
    return _os.readlink(fspath(path))


def getpid():
    return _os.getpid()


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
