import _viper
import abc as _abc

SEEK_SET, SEEK_CUR, SEEK_END = 0, 1, 2
DEFAULT_BUFFER_SIZE = 8192
_open = open
UnsupportedOperation = _viper.UnsupportedOperation
BlockingIOError = BlockingIOError
open = _open


def open_code(path): return _open(path, "rb")


def text_encoding(encoding, stacklevel=2):
    return "utf-8" if encoding is None else encoding


class _IOBase:
    closed = False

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
            raise ValueError("I/O operation on closed file.")

    def _checkReadable(self, msg=None):
        if not self.readable():
            raise UnsupportedOperation("File or stream is not readable.")

    def _checkWritable(self, msg=None):
        if not self.writable():
            raise UnsupportedOperation("File or stream is not writable.")

    def _checkSeekable(self, msg=None):
        if not self.seekable():
            raise UnsupportedOperation("File or stream is not seekable.")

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
        out = bytearray()
        while size is None or size < 0 or len(out) < size:
            b = self.read(1)
            if not b:
                break
            out += b
            if b == b"\n":
                break
        return bytes(out)

    def readlines(self, hint=-1):
        if hint is None or hint <= 0:
            return list(self)
        out, n = [], 0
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

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def readinto1(self, b):
        data = self.read1(len(b))
        b[:len(data)] = data
        return len(data)


class _TextIOBase(_IOBase):
    encoding = errors = newlines = None


class FileIO(_RawIOBase):
    """Really a native object; only subclasses are made of this."""
    def __new__(cls, file=None, mode="r", closefd=True, opener=None, *args, **kwargs):
        return _raw(file, mode, closefd, opener) if cls is FileIO else super().__new__(cls)

    def __init__(self, file, mode="r", closefd=True, opener=None): self._f = _raw(file, mode, closefd, opener)

    @property
    def closed(self): return self._f.closed

    @property
    def name(self): return self._f.name

    @property
    def mode(self): return self._f.mode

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
        try:
            super().close()
        finally:
            self._f.close()


def _raw(file, mode, closefd, opener):
    if mode.replace("b", "", 1).replace("+", "", 1) not in ("r", "w", "a", "x"):
        raise ValueError(f"invalid mode: {mode}" if set(mode) - set("rwaxb+") else "Must have exactly one of create/read/write/append mode and at most one plus")
    return _open(file, mode if "b" in mode else mode + "b", 0, closefd=closefd, opener=opener)


class _Buffered(_BufferedIOBase):
    def __init__(self, raw, buffer_size=DEFAULT_BUFFER_SIZE):
        if buffer_size <= 0:
            raise ValueError("invalid buffer size")
        self.raw, self._size, self._buf, self._pos, self._out = raw, buffer_size, b"", 0, []
        self._pending = 0

    def readable(self): return self.raw.readable()
    def writable(self): return self.raw.writable()
    def seekable(self): return self.raw.seekable()
    def fileno(self): return self.raw.fileno()
    def isatty(self): return self.raw.isatty()

    @property
    def closed(self): return self.raw.closed

    @property
    def name(self): return self.raw.name

    @property
    def mode(self): return self.raw.mode

    def close(self):
        if self.raw is not None and not self.closed:
            try:
                self.flush()
            finally:
                self.raw.close()

    def detach(self):
        self.flush()
        raw, self.raw = self.raw, None
        return raw


class BufferedReader(_Buffered):
    def __new__(cls, raw=None, buffer_size=DEFAULT_BUFFER_SIZE, *args, **kwargs):
        if cls is BufferedReader and _viper.file_layer(raw) == 1 and raw.readable() and buffer_size > 0:
            return _viper.file_buffer(raw, buffer_size)
        return super().__new__(cls)

    def __init__(self, raw, buffer_size=DEFAULT_BUFFER_SIZE):
        if not raw.readable():
            raise OSError('"raw" argument must be readable.')
        super().__init__(raw, buffer_size)

    def writable(self): return False
    def flush(self): self._checkClosed()

    def _raw_read(self, n):
        b = bytearray(n)
        k = self.raw.readinto(b)
        return None if k is None else bytes(memoryview(b)[:k])

    def read(self, size=-1):
        self._checkClosed()
        have = self._buf[self._pos:]
        if size is None or size < 0:
            self._buf, self._pos = b"", 0
            parts = [have]
            while True:
                b = self._raw_read(max(self._size, 65536))
                if not b:
                    break
                parts.append(b)
            data = b"".join(parts)
            return data if data or b is not None else None
        if size <= len(have):
            self._pos += size
            return have[:size]
        parts, n = [have], len(have)
        self._buf, self._pos = b"", 0
        b = b""
        while n < size:
            b = self._raw_read(max(self._size, size - n))
            if not b:
                break
            parts.append(b)
            n += len(b)
        data = b"".join(parts)
        self._buf = data[size:]
        return data[:size] if data or b is not None else None

    def _fill(self):
        if self._pos >= len(self._buf):
            self._buf, self._pos = self._raw_read(self._size) or b"", 0
        return len(self._buf) - self._pos

    def peek(self, size=0):
        self._checkClosed()
        self._fill()
        return self._buf[self._pos:]

    def read1(self, size=-1):
        self._checkClosed()
        if size is None or size < 0:
            size = self._size
        if size == 0:
            return b""
        self._fill()
        data = self._buf[self._pos:self._pos + size]
        self._pos += len(data)
        return data

    def readline(self, size=-1):
        self._checkClosed()
        parts, n = [], 0
        limit = -1 if size is None else size
        while limit < 0 or n < limit:
            if not self._fill():
                break
            i = self._buf.find(b"\n", self._pos)
            end = len(self._buf) if i < 0 else i + 1
            if limit >= 0:
                end = min(end, self._pos + limit - n)
            piece = self._buf[self._pos:end]
            self._pos = end
            parts.append(piece)
            n += len(piece)
            if piece[-1:] == b"\n":
                break
        return b"".join(parts)

    def tell(self): return self.raw.tell() - (len(self._buf) - self._pos)

    def seek(self, pos, whence=0):
        if whence == 1:
            pos, whence = self.tell() + pos, 0
        self._buf, self._pos = b"", 0
        return self.raw.seek(pos, whence)


class BufferedWriter(_Buffered):
    def __new__(cls, raw=None, buffer_size=DEFAULT_BUFFER_SIZE, *args, **kwargs):
        if cls is BufferedWriter and _viper.file_layer(raw) == 1 and raw.writable() and buffer_size > 0:
            return _viper.file_buffer(raw, buffer_size)
        return super().__new__(cls)

    def __init__(self, raw, buffer_size=DEFAULT_BUFFER_SIZE):
        if not raw.writable():
            raise OSError('"raw" argument must be writable.')
        super().__init__(raw, buffer_size)

    def readable(self): return False

    def write(self, b):
        if isinstance(b, str):
            raise TypeError("a bytes-like object is required, not 'str'")
        self._checkClosed()
        b = bytes(b)
        if self._pending + len(b) > self._size:
            self.flush()
        self._out.append(b)
        self._pending += len(b)
        if self._pending > self._size:
            self.flush()
        return len(b)

    def flush(self):
        self._checkClosed()
        data = b"".join(self._out)
        while data:
            n = self.raw.write(data)
            if n is None:
                self._out, self._pending = [data], len(data)
                raise BlockingIOError(11, "write could not complete without blocking", 0)
            data = data[n:]
        self._out, self._pending = [], 0

    def tell(self): return self.raw.tell() + self._pending

    def seek(self, pos, whence=0):
        self.flush()
        return self.raw.seek(pos, whence)


class BufferedRandom(BufferedReader): pass


class BufferedRWPair(_BufferedIOBase):
    def __init__(self, reader, writer, buffer_size=DEFAULT_BUFFER_SIZE):
        self.reader, self.writer = BufferedReader(reader, buffer_size), BufferedWriter(writer, buffer_size)

    def read(self, size=-1): return self.reader.read(size)
    def readinto(self, b): return self.reader.readinto(b)
    def readline(self, size=-1): return self.reader.readline(size)
    def peek(self, size=0): return self.reader.peek(size)
    def read1(self, size=-1): return self.reader.read1(size)
    def write(self, b): return self.writer.write(b)
    def flush(self): self.writer.flush()
    def readable(self): return True
    def writable(self): return True

    def close(self):
        try:
            self.writer.close()
        finally:
            self.reader.close()

    @property
    def closed(self): return self.writer.closed


class _Memory:
    """Shared by StringIO and BytesIO: chunks are joined lazily so that writing at the end is cheap."""

    def _init(self, empty, value):
        self._empty, self._parts, self._n, self._pos = empty, [value] if value else [], len(value), 0

    _closed_text = "I/O operation on closed file."

    def _check(self):
        if self.closed:
            raise ValueError(self._closed_text)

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
        self._check()
        size = self._pos if size is None else size
        if size < 0:
            raise ValueError(f"Negative size value {size}")
        v = self.getvalue()[:size]
        self._parts, self._n = [v], len(v)
        return size

    def readable(self): return True
    def writable(self): return True
    def seekable(self): return True


class StringIO(_Memory, _TextIOBase):
    encoding = errors = None
    line_buffering = False
    _closed_text = "I/O operation on closed file"

    def __init__(self, initial_value="", newline="\n"):
        if newline is not None and not isinstance(newline, str):
            raise TypeError(f"newline must be str or None, not {type(newline).__name__}")
        if newline not in (None, "", "\n", "\r", "\r\n"):
            raise ValueError(f"illegal newline value: {newline!r}")
        if initial_value is not None and not isinstance(initial_value, str):
            raise TypeError(f"initial_value must be str or None, not {type(initial_value).__name__}")
        self._newline, self._seen = newline, 0
        self._init("", self._translate(initial_value or ""))

    def _translate(self, s):
        """What is stored for a written text."""
        nl = self._newline
        if nl == "\n":
            return s
        if nl:
            return s.replace("\n", nl)
        both = s.count("\r\n")
        self._seen |= (s.count("\r") > both) | (s.count("\n") > both) << 1 | (both > 0) << 2
        return s.replace("\r\n", "\n").replace("\r", "\n") if nl is None else s

    @property
    def newlines(self):
        found = tuple([x for i, x in enumerate(("\r", "\n", "\r\n")) if self._seen >> i & 1])
        return None if not found else found[0] if len(found) == 1 else found

    def write(self, s):
        if not isinstance(s, str):
            raise TypeError(f"string argument expected, got '{type(s).__name__}'")
        if self._newline == "\n":
            return self._put(s)
        self._put(self._translate(s))
        return len(s)

    def readline(self, size=-1):
        nl = self._newline
        if nl is None or nl == "\n":
            return super().readline(size)
        v = self.getvalue()
        a = self._pos
        if a >= self._n:
            return ""
        if nl:
            i = v.find(nl, a)
            b = self._n if i < 0 else i + len(nl)
        else:                                      # any of the three
            b, i = v.find("\n", a) + 1 or self._n, v.find("\r", a)
            if 0 <= i < b - 1 and v[i:i + 2] != "\r\n":
                b = i + 1
        if size is not None and size >= 0:
            b = min(b, a + size)
        self._pos = b
        return v[a:b]

    def seek(self, pos, whence=0):
        self._check()
        if whence not in (0, 1, 2):
            raise ValueError(f"Invalid whence ({whence}, should be 0, 1 or 2)")
        if whence == 0 and pos < 0:
            raise ValueError(f"Negative seek position {pos}")
        if whence and pos:
            raise OSError("Can't do nonzero cur-relative seeks")
        return super().seek(pos, whence)


class BytesIO(_Memory, _BufferedIOBase):
    _view = None

    def __init__(self, initial_bytes=b""):
        self._init(b"", bytes(memoryview(initial_bytes)) if initial_bytes else b"")

    def _exported(self):
        """Takes back what was written through getbuffer()."""
        view, data = self._view
        try:
            len(view)
            released = False
        except ValueError:
            released, self._view = True, None
        self._parts = [bytes(data)]
        return not released

    def getvalue(self):
        if self._view is not None:
            self._check()
            self._exported()
        return super().getvalue()

    def _resize(self):
        if self._view is not None and self._exported():
            raise BufferError("Existing exports of data: object cannot be re-sized")

    def write(self, b):
        if self._view is not None:
            self._check()
            self._resize()
        if type(b) is bytes:
            return self._put(b)
        self._check()
        if isinstance(b, str):
            raise TypeError("a bytes-like object is required, not 'str'")
        return self._put(bytes(memoryview(b)))

    def truncate(self, size=None):
        self._resize()
        return super().truncate(size)

    def seek(self, pos, whence=0):
        self._check()
        if whence == 0 and pos < 0:
            raise ValueError(f"negative seek value {pos}")
        return super().seek(pos, whence)

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def getbuffer(self):
        data = bytearray(self.getvalue())
        self._view = memoryview(data), data
        return self._view[0]

    read1 = _Memory.read


class TextIOWrapper(_TextIOBase):
    def __new__(cls, buffer=None, encoding=None, errors=None, newline=None, line_buffering=False, write_through=False, *args, **kwargs):
        if cls is TextIOWrapper and _viper.file_layer(buffer) == 2:
            return _viper.file_text(buffer, "utf-8" if encoding in (None, "locale") else encoding, errors or "strict", newline, line_buffering, write_through)
        return super().__new__(cls)

    def __init__(self, buffer, encoding=None, errors=None, newline=None, line_buffering=False, write_through=False):
        if newline not in (None, "", "\n", "\r", "\r\n"):
            raise ValueError(f"illegal newline value: {newline}")
        if encoding in (None, "locale"):
            encoding = "utf-8"
        import codecs
        info = codecs.lookup(encoding)
        self.buffer, self.encoding, self.errors = buffer, encoding, errors or "strict"
        self._newline, self.line_buffering = newline, line_buffering
        self._dec, self._enc = info.incrementaldecoder(self.errors), info.incrementalencoder(self.errors)
        self._text, self._pos, self._cr, self._eof = "", 0, False, False

    @property
    def closed(self): return self.buffer.closed

    @property
    def name(self): return self.buffer.name

    def readable(self): return self.buffer.readable()
    def writable(self): return self.buffer.writable()
    def seekable(self): return self.buffer.seekable()
    def fileno(self): return self.buffer.fileno()
    def isatty(self): return self.buffer.isatty()

    def write(self, s):
        if not isinstance(s, str):
            raise TypeError(f"write() argument must be str, not {type(s).__name__}")
        nl = self._newline
        t = s
        if nl is None:
            import os
            nl = os.linesep
        if nl not in ("", "\n"):
            t = s.replace("\n", nl)
        self.buffer.write(self._enc.encode(t))
        if self.line_buffering and ("\n" in s or "\r" in s):
            self.flush()
        return len(s)

    def _more(self):
        """Decode another chunk; False at the end of the stream."""
        if self._eof:
            return False
        read = getattr(self.buffer, "read1", self.buffer.read)
        b = read(DEFAULT_BUFFER_SIZE)
        self._eof = not b
        t = self._dec.decode(b or b"", self._eof)
        if self._newline is None:
            if self._cr:
                t, self._cr = "\r" + t, False
            if t.endswith("\r") and not self._eof:
                t, self._cr = t[:-1], True
            t = t.replace("\r\n", "\n").replace("\r", "\n")
        self._text, self._pos = self._text[self._pos:] + t, 0
        return True

    def read(self, size=-1):
        self._checkClosed()
        if size is None or size < 0:
            parts = [self._text[self._pos:]]
            self._text, self._pos = "", 0
            while self._more():
                parts.append(self._text)
                self._text = ""
            return "".join(parts)
        while len(self._text) - self._pos < size and self._more():
            pass
        t = self._text[self._pos:self._pos + size]
        self._pos += len(t)
        return t

    def _line_end(self):
        t, p, nl = self._text, self._pos, self._newline
        if nl != "":
            nl = nl or "\n"
            i = t.find(nl, p)
            return -1 if i < 0 else i + len(nl)
        a, b = t.find("\n", p), t.find("\r", p)
        if b >= 0 and (a < 0 or b < a):
            if b + 1 == len(t) and not self._eof:
                return -1
            return b + 2 if t[b + 1:b + 2] == "\n" else b + 1
        return a + 1 if a >= 0 else -1

    def readline(self, size=-1):
        self._checkClosed()
        end = self._line_end()
        while end < 0 and self._more():
            end = self._line_end()
        if end < 0:
            end = len(self._text)
        if size is not None and size >= 0:
            end = min(end, self._pos + size)
        t = self._text[self._pos:end]
        self._pos = end
        return t

    def flush(self): self.buffer.flush()

    def seek(self, pos, whence=0):
        self.flush()
        self._text, self._pos, self._cr, self._eof = "", 0, False, False
        self._dec.reset()
        return self.buffer.seek(pos, whence)

    def tell(self):
        if self._text[self._pos:] or self._cr:
            raise UnsupportedOperation("telling position after a partial read is not supported by Viper")
        return self.buffer.tell()

    def detach(self):
        self.flush()
        b, self.buffer = self.buffer, None
        return b

    def close(self):
        if self.buffer is not None and not self.closed:
            try:
                self.flush()
            finally:
                self.buffer.close()


# The classes above are written in C in CPython; these are the ones to derive from, and to register others in.
class IOBase(_IOBase, metaclass=_abc.ABCMeta): pass
class RawIOBase(_RawIOBase, IOBase): pass
class BufferedIOBase(_BufferedIOBase, IOBase): pass
class TextIOBase(_TextIOBase, IOBase): pass


for _base, _types in ((RawIOBase, (FileIO,)), (BufferedIOBase, (BytesIO, BufferedReader, BufferedWriter, BufferedRandom, BufferedRWPair)), (TextIOBase, (StringIO, TextIOWrapper))):
    for _t in _types:
        _base.register(_t)


class IncrementalNewlineDecoder:
    def __init__(self, decoder, translate, errors="strict"): self.decoder, self.translate, self._cr = decoder, translate, False

    def decode(self, input, final=False):
        t = input if self.decoder is None else self.decoder.decode(input, final)
        if self._cr and (t or final):
            t, self._cr = "\r" + t, False
        if t.endswith("\r") and not final:
            t, self._cr = t[:-1], True
        return t.replace("\r\n", "\n").replace("\r", "\n") if self.translate else t


# Files opened by the interpreter are native objects, one class for each layer.
for _base, _types in ((RawIOBase, _viper.file_types[:1]), (BufferedIOBase, _viper.file_types[1:4]), (TextIOBase, _viper.file_types[4:])):
    for _t in _types:
        _viper.register(_base, _t)
for _c, _t in zip((FileIO, BufferedReader, BufferedWriter, BufferedRandom, TextIOWrapper), _viper.file_types):
    _viper.register(_c, _t)
