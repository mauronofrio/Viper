SEEK_SET, SEEK_CUR, SEEK_END = 0, 1, 2
DEFAULT_BUFFER_SIZE = 8192
_open = open


class UnsupportedOperation(OSError, ValueError):
    pass


def open(*a, **k):
    return _open(*a, **k)


open_code = open


def text_encoding(encoding, stacklevel=2):
    return "utf-8" if encoding is None else encoding


class IOBase:
    closed = False

    def close(self): self.closed = True
    def flush(self): pass
    def readable(self): return False
    def writable(self): return False
    def seekable(self): return False
    def isatty(self): return False
    def fileno(self): raise UnsupportedOperation("fileno")
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
    def __iter__(self): return self

    def __next__(self):
        line = self.readline()
        if not line:
            raise StopIteration
        return line

    def readlines(self, hint=-1): return list(self)

    def writelines(self, lines):
        for x in lines:
            self.write(x)


class RawIOBase(IOBase): pass
class BufferedIOBase(IOBase): pass
class TextIOBase(IOBase): pass
class FileIO(RawIOBase): pass
class BufferedReader(BufferedIOBase): pass
class BufferedWriter(BufferedIOBase): pass
class BufferedRandom(BufferedIOBase): pass


class _Memory:
    """Shared by StringIO and BytesIO: chunks are joined lazily so that writing at the end is cheap."""

    def _init(self, empty, value):
        self._empty, self._parts, self._n, self._pos = empty, [value] if value else [], len(value), 0

    def _check(self):
        if self.closed:
            raise ValueError("I/O operation on closed file.")

    def getvalue(self):
        self._check()
        if len(self._parts) != 1:
            self._parts = [self._empty.join(self._parts)]
        return self._parts[0]

    def _put(self, s):
        self._check()
        n = len(s)
        if not n:
            return 0
        if self._pos == self._n:
            self._parts.append(s)
            self._n += n
        else:
            v = self.getvalue()
            if self._pos > self._n:
                v += (b"\0" if self._empty == b"" else "\0") * (self._pos - self._n)
            v = v[:self._pos] + s + v[self._pos + n:]
            self._parts, self._n = [v], len(v)
        self._pos += n
        return n

    def read(self, n=-1):
        v = self.getvalue()
        a = self._pos
        b = self._n if n is None or n < 0 else min(self._n, a + n)
        if a >= self._n:
            return self._empty
        self._pos = b
        return v[a:b]

    def readline(self, size=-1):
        v = self.getvalue()
        a = self._pos
        if a >= self._n:
            return self._empty
        i = v.find(b"\n" if self._empty == b"" else "\n", a)
        b = self._n if i < 0 else i + 1
        if size is not None and size >= 0:
            b = min(b, a + size)
        self._pos = b
        return v[a:b]

    def tell(self):
        self._check()
        return self._pos

    def seek(self, pos, whence=0):
        self._check()
        self._pos = max(0, pos + (0 if whence == 0 else self._pos if whence == 1 else self._n))
        return self._pos

    def truncate(self, size=None):
        size = self._pos if size is None else size
        v = self.getvalue()[:size]
        self._parts, self._n = [v], len(v)
        return size

    def readable(self): return True
    def writable(self): return True
    def seekable(self): return True


class StringIO(_Memory, TextIOBase):
    def __init__(self, initial_value="", newline="\n"):
        self._init("", initial_value or "")

    def write(self, s):
        if not isinstance(s, str):
            raise TypeError(f"string argument expected, got '{type(s).__name__}'")
        return self._put(s)


class BytesIO(_Memory, BufferedIOBase):
    def __init__(self, initial_bytes=b""):
        self._init(b"", bytes(initial_bytes or b""))

    def write(self, b):
        return self._put(bytes(b))

    def getbuffer(self):
        return self.getvalue()

    read1 = _Memory.read


class TextIOWrapper(TextIOBase):
    def __init__(self, buffer, encoding=None, errors=None, newline=None, line_buffering=False, write_through=False):
        self.buffer, self.encoding, self.errors = buffer, encoding or "utf-8", errors or "strict"
        self._r = None

    def write(self, s):
        self.buffer.write(s.encode(self.encoding))
        return len(s)

    def _load(self):
        if self._r is None:
            self._r = StringIO(self.buffer.read().decode(self.encoding).replace("\r\n", "\n"))
        return self._r

    def read(self, n=-1): return self._load().read(n)
    def readline(self, n=-1): return self._load().readline(n)
    def flush(self): self.buffer.flush()

    def detach(self):
        self.flush()
        b, self.buffer = self.buffer, None
        return b

    def close(self):
        if not self.closed:
            self.flush()
            self.buffer.close()
            self.closed = True
