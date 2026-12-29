import _membuf
import _viper
import abc as _abc
import errno
import sys as _sys
from _operator import index as _index
from _thread import allocate_lock as Lock

__all__ = ["BlockingIOError", "open", "open_code", "IOBase", "RawIOBase", "FileIO", "BytesIO", "StringIO", "BufferedIOBase", "BufferedReader", "BufferedWriter", "BufferedRWPair", "BufferedRandom",
           "TextIOBase", "TextIOWrapper", "UnsupportedOperation", "SEEK_SET", "SEEK_CUR", "SEEK_END", "DEFAULT_BUFFER_SIZE", "text_encoding", "IncrementalNewlineDecoder"]
SEEK_SET, SEEK_CUR, SEEK_END = 0, 1, 2
DEFAULT_BUFFER_SIZE = 8192
_open = open
UnsupportedOperation = _viper.UnsupportedOperation
BlockingIOError = BlockingIOError
valid_seek_flags = {0, 1, 2}
_sys.modules["_io"] = _sys.modules[__name__]        # where the classes say they are from
_linesep = _viper.linesep
open = _open


def _name(v): return "None" if v is None else type(v).__name__


def _codec_name(s):
    s.encode()
    if "\0" in s:
        raise ValueError("embedded null character")


def open_code(path): return _open(path, "rb")


def text_encoding(encoding, stacklevel=2):
    return "utf-8" if encoding is None else encoding


class _IOBase:
    closed = _finalizing = False

    def __del__(self):
        """What was not closed is closed now, which writes what still waits in a buffer."""
        try:
            closed = self.closed
        except Exception:
            return
        if not closed:
            try:
                self._finalizing = True
            except Exception:
                pass
            self.close()

    def close(self):
        if not self.closed:
            try:
                self.flush()
            finally:
                self.closed = True

    def flush(self): self._checkClosed()
    def readable(self): return False
    def writable(self): return False
    def seekable(self): return False
    def isatty(self): return False
    def fileno(self): raise UnsupportedOperation("fileno")
    def seek(self, pos, whence=0): raise UnsupportedOperation("seek")
    def tell(self): return self.seek(0, 1)
    def truncate(self, size=None): raise UnsupportedOperation("truncate")
    def __exit__(self, *a): self.close()

    def _checkClosed(self, msg=None):
        if self.closed:
            raise ValueError("I/O operation on closed file." if msg is None else msg)

    def _checkReadable(self, msg=None):
        if not self.readable():
            raise UnsupportedOperation("File or stream is not readable.")
        return True

    def _checkWritable(self, msg=None):
        if not self.writable():
            raise UnsupportedOperation("File or stream is not writable.")
        return True

    def _checkSeekable(self, msg=None):
        if not self.seekable():
            raise UnsupportedOperation("File or stream is not seekable.")
        return True

    def __enter__(self):
        self._checkClosed()
        return self

    def __iter__(self):
        self._checkClosed()
        return self

    def __next__(self):
        line = self.readline()
        if not line:
            raise StopIteration
        return line

    def readline(self, size=-1):
        size = -1 if size is None else _index(size)
        peek = getattr(self, "peek", None)
        out = bytearray()
        while size < 0 or len(out) < size:
            n = 1
            if peek is not None:
                ahead = peek(1)
                if not isinstance(ahead, bytes):
                    raise OSError(f"peek() should have returned a bytes object, not '{_name(ahead)}'")
                if ahead:
                    n = ahead.find(b"\n") + 1 or len(ahead)
                    if size >= 0:
                        n = min(n, size - len(out))
            b = self.read(n)
            if not isinstance(b, bytes):
                raise OSError(f"read() should have returned a bytes object, not '{_name(b)}'")
            if not b:
                break
            out += b
            if out.endswith(b"\n"):
                break
        return bytes(out)

    def readlines(self, hint=-1):
        if hint is not None and not hasattr(type(hint), "__index__"):
            raise TypeError(f"argument should be integer or None, not '{type(hint).__name__}'")
        if hint is None or _index(hint) <= 0:
            return list(self)
        out, n, hint = [], 0, _index(hint)
        for line in self:
            out.append(line)
            n += len(line)
            if n >= hint:
                break
        return out

    def writelines(self, lines):
        for x in lines:
            self.write(x)


class _RawIOBase(_IOBase):
    def read(self, size=-1):
        if size is None or size < 0:
            return self.readall()
        b = bytearray(size)
        n = self.readinto(b)
        return None if n is None else bytes(b[:n])

    def readall(self):
        parts = []
        while True:
            b = self.read(DEFAULT_BUFFER_SIZE)
            if not b:
                return b"".join(parts) if parts or b is not None else None
            parts.append(b)


class _BufferedIOBase(_IOBase):
    def detach(self): raise UnsupportedOperation("detach")
    def read(self, size=-1): raise UnsupportedOperation("read")
    def read1(self, size=-1): raise UnsupportedOperation("read1")
    def write(self, b): raise UnsupportedOperation("write")

    def readinto(self, b):
        return self._readinto(b, False)

    def readinto1(self, b):
        return self._readinto(b, True)

    def _readinto(self, b, read1):
        b = memoryview(b).cast("B")
        data = self.read1(len(b)) if read1 else self.read(len(b))
        if not isinstance(data, bytes):
            raise TypeError("read() should return bytes")
        if len(data) > len(b):
            raise ValueError(f"read() returned too much data: {len(b)} bytes requested, {len(data)} returned")
        b[:len(data)] = data
        return len(data)


class _TextIOBase(_IOBase):
    encoding = errors = newlines = None

    def detach(self): raise UnsupportedOperation("detach")
    def read(self, size=-1): raise UnsupportedOperation("read")
    def readline(self, size=-1): raise UnsupportedOperation("readline")
    def write(self, s): raise UnsupportedOperation("write")


class FileIO(_RawIOBase):
    """Really a native object; only subclasses are made of this."""
    def __new__(cls, file=None, mode="r", closefd=True, opener=None, *args, **kwargs):
        return _raw(file, mode, closefd, opener) if cls is FileIO else super().__new__(cls)

    def __init__(self, file, mode="r", closefd=True, opener=None):
        self._f = _raw(file, mode, closefd, opener)

    @property
    def closed(self): return self._f.closed

    @property
    def name(self): return self._f.name

    @name.setter
    def name(self, value): self._f.name = value

    @property
    def mode(self): return self._f.mode

    @property
    def _blksize(self): return self._f._blksize

    def __repr__(self):
        r = repr(self._f)
        return r.replace("_io.FileIO", type(self).__name__, 1)

    @property
    def closefd(self): return self._f.closefd

    def read(self, size=-1): return self._f.read(size)
    def readall(self): return self._f.readall()
    def readinto(self, b): return self._f.readinto(b)
    def write(self, b): return self._f.write(b)
    def seek(self, pos, whence=0): return self._f.seek(pos, whence)
    def tell(self): return self._f.tell()
    def truncate(self, size=None): return self._f.truncate(size)
    def fileno(self): return self._f.fileno()
    def isatty(self): return self._f.isatty()
    def readable(self): return self._f.readable()
    def writable(self): return self._f.writable()
    def seekable(self): return self._f.seekable()

    def close(self):
        if not self.closed:
            if self._finalizing and self._f.closefd:
                _viper.warn("ResourceWarning", f"unclosed file {self!r}")
            try:
                self.flush()
            finally:
                self._f.close()


def _raw(file, mode, closefd, opener):
    if not isinstance(mode, str):
        raise TypeError(f"FileIO() argument 'mode' must be str, not {_name(mode)}")
    if mode.replace("b", "", 1).replace("+", "", 1) not in ("r", "w", "a", "x"):
        raise ValueError(f"invalid mode: {mode}" if set(mode) - set("rwaxb+") else "Must have exactly one of create/read/write/append mode and at most one plus")
    return _open(file, mode if "b" in mode else mode + "b", 0, closefd=closefd, opener=opener)


def _state(pos, rest, nth, last):
    """Checks a pickled position and the attributes that come with it."""
    if not isinstance(pos, int):
        raise TypeError(f"{nth} item of state must be an integer, {'got' if nth == 'third' else 'not'} {_name(pos)}")
    if pos < 0:
        raise ValueError("position value cannot be negative")
    if rest is not None and not isinstance(rest, dict):
        raise TypeError(f"{last} item of state should be a dict, got a {_name(rest)}")


_layers_ = None
class StringIO(_TextIOBase):
    __module__ = "_io"
    encoding = errors = None

    def __init__(self, initial_value="", newline="\n"):
        if newline is not None and not isinstance(newline, str):
            raise TypeError(f"newline must be str or None, not {type(newline).__name__}")
        if newline not in (None, "", "\n", "\r", "\r\n"):
            raise ValueError(f"illegal newline value: {newline!r}")
        if initial_value is not None and not isinstance(initial_value, str):
            raise TypeError(f"initial_value must be str or None, not {type(initial_value).__name__}")
        self._newline = newline
        self._buf = _membuf.text(str(initial_value or ""), ("\n", None, "", "\r", "\r\n").index(newline))

    read, readline, __next__ = _membuf.text_read, _membuf.text_readline, _membuf.text_next
    getvalue, write = _membuf.text_value, _membuf.text_write
    seek, tell, truncate = _membuf.text_seek, _membuf.text_tell, _membuf.text_truncate
    _check, _found = _membuf.text_check, _membuf.text_seen

    def __iter__(self): return self._checkClosed() or self
    def isatty(self): return self._checkClosed() or False
    def flush(self): pass

    def writelines(self, lines):
        self._checkClosed()
        for x in lines:
            self.write(x)

    def readable(self): return self._check() or True
    def writable(self): return self._check() or True
    def seekable(self): return self._check() or True

    @property
    def line_buffering(self): return self._check() or False

    @property
    def newlines(self):
        seen = self._found()
        found = tuple([x for i, x in enumerate(("\r", "\n", "\r\n")) if seen >> i & 1])
        return None if not found else found[0] if len(found) == 1 else found

    def close(self):
        if not self.closed:
            _membuf.text_close(self._buf)
            self.closed = True

    def __getstate__(self):
        rest = {k: v for k, v in self.__dict__.items() if k not in ("_buf", "_newline", "closed")}
        return self.getvalue(), self._newline, self.tell(), rest or None

    def __setstate__(self, state):
        if self.closed:
            raise ValueError("I/O operation on closed file")
        if not isinstance(state, tuple) or len(state) < 4:
            raise TypeError(f"_io.StringIO.__setstate__ argument should be 4-tuple, got {_name(state)}")
        value, newline, pos, rest = state[:4]
        if value is not None and not isinstance(value, str):
            raise TypeError(f"initial_value must be str or None, not {_name(value)}")
        StringIO.__init__(self, "", newline)
        _state(pos, rest, "third", "fourth")
        self._newline = newline
        self._buf = _membuf.text(value, 0)                      # it has been translated already
        _membuf.text_mode(self._buf, ("\n", None, "", "\r", "\r\n").index(newline))
        self.seek(pos)
        if rest:
            self.__dict__.update(rest)


class BytesIO(_BufferedIOBase):
    __module__ = "_io"

    def __init__(self, initial_bytes=b""):
        if "_buf" in self.__dict__:
            _membuf.check(self._buf)
        self._buf = _membuf.make(b"" if initial_bytes is None else initial_bytes)

    read, read1, readline, __next__ = _membuf.read, _membuf.read1, _membuf.readline, _membuf.__next__
    getvalue, getbuffer, write = _membuf.getvalue, _membuf.getbuffer, _membuf.write
    seek, tell, truncate = _membuf.seek, _membuf.tell, _membuf.truncate

    def readable(self): return self._checkClosed() or True
    def writable(self): return self._checkClosed() or True
    def seekable(self): return self._checkClosed() or True

    def isatty(self): return self._checkClosed() or False
    def __iter__(self): return self

    def readinto(self, b):
        self._checkClosed()
        m = memoryview(b)
        if m.readonly:
            raise TypeError(f"readinto() argument must be read-write bytes-like object, not {type(b).__name__}")
        if m.format != "B" or m.ndim != 1:
            m = m.cast("B")
        data = BytesIO.read(self, m.nbytes)
        m[:len(data)] = data
        return len(data)

    def writelines(self, lines):
        self._checkClosed()
        for x in lines:
            BytesIO.write(self, x)

    def close(self):
        if not self.closed:
            _membuf.close(self._buf)
            self.closed = True

    def __getstate__(self):
        rest = {k: v for k, v in self.__dict__.items() if k not in ("_buf", "closed")}
        return self.getvalue(), self.tell(), rest or None

    def __setstate__(self, state):
        self._checkClosed()
        if not isinstance(state, tuple) or len(state) < 3:
            raise TypeError(f"_io.BytesIO.__setstate__ argument should be 3-tuple, got {_name(state)}")
        value, pos, rest = state[:3]
        BytesIO.__init__(self, value)
        _state(pos, rest, "second", "third")
        self.seek(pos)
        if rest:
            self.__dict__.update(rest)


# The classes above are written in C in CPython; these are the ones to derive from, and to register others in.
class IOBase(_IOBase, metaclass=_abc.ABCMeta): pass
class RawIOBase(_RawIOBase, IOBase): pass
class BufferedIOBase(_BufferedIOBase, IOBase): pass
class TextIOBase(_TextIOBase, IOBase): pass


for _base, _types in ((RawIOBase, (FileIO,)), (BufferedIOBase, (BytesIO, BufferedReader, BufferedWriter, BufferedRandom, BufferedRWPair)), (TextIOBase, (StringIO, TextIOWrapper))):
    for _t in _types:
        _base.register(_t)


# Files opened by the interpreter are native objects: these are their classes, one for each layer.
_viper.file_types(FileIO, BufferedReader, BufferedWriter, BufferedRandom, TextIOWrapper)
