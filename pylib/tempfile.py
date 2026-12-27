import os
import shutil

tempdir = None
template = "tmp"


def gettempdir():
    global tempdir
    if tempdir is None:
        for v in ("TMPDIR", "TEMP", "TMP"):
            d = os.environ.get(v)
            if d and os.path.isdir(d):
                tempdir = os.path.abspath(d)
                break
        else:
            tempdir = "/tmp" if os.path.isdir("/tmp") else os.getcwd()
    return tempdir


def gettempprefix():
    return template


def _name(suffix, prefix, dir):
    while True:
        r = "".join(["abcdefghijklmnopqrstuvwxyz0123456789_"[b % 37] for b in os.urandom(8)])
        p = os.path.join(gettempdir() if dir is None else dir, (template if prefix is None else prefix) + r + (suffix or ""))
        if not os.path.exists(p):
            return os.path.abspath(p)


def mkdtemp(suffix=None, prefix=None, dir=None):
    p = _name(suffix, prefix, dir)
    os.mkdir(p)
    return p


def mktemp(suffix="", prefix=template, dir=None):
    return _name(suffix, prefix, dir)


class TemporaryDirectory:
    def __init__(self, suffix=None, prefix=None, dir=None, ignore_cleanup_errors=False, *, delete=True):
        self.name = mkdtemp(suffix, prefix, dir)
        self._ignore, self._delete = ignore_cleanup_errors, delete

    def __enter__(self): return self.name

    def __exit__(self, *a):
        if self._delete:
            self.cleanup()

    def cleanup(self):
        if os.path.exists(self.name):
            shutil.rmtree(self.name, self._ignore)

    def __repr__(self): return f"<TemporaryDirectory {self.name!r}>"


class _TemporaryFileWrapper:
    def __init__(self, f, name, delete=True, delete_on_close=True):
        self.file, self.name, self.delete = f, name, delete

    def __getattr__(self, n): return getattr(self.file, n)
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
    def __iter__(self): return iter(self.file)

    def close(self):
        if not self.file.closed:
            self.file.close()
            if self.delete:
                os.unlink(self.name)


def NamedTemporaryFile(mode="w+b", buffering=-1, encoding=None, newline=None, suffix=None, prefix=None, dir=None,
                       delete=True, *, errors=None, delete_on_close=True):
    p = _name(suffix, prefix, dir)
    kw = {} if "b" in mode else {"encoding": encoding}
    return _TemporaryFileWrapper(open(p, mode, **kw), p, delete)


TemporaryFile = NamedTemporaryFile
