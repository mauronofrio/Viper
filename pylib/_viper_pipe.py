"""Files over the pipes of a child process. drain() reads one in the background, for Popen.communicate."""
import io

import _proc


class Pipe(io.RawIOBase):
    def __init__(self, fd, mode): self._fd, self.mode, self.name, self._drain = fd, mode, fd, None
    def readable(self): return "r" in self.mode
    def writable(self): return "w" in self.mode
    def seekable(self): return False
    def isatty(self): return False

    def fileno(self):
        if self.closed:
            raise ValueError("I/O operation on closed file")
        return self._fd

    def flush(self): pass

    def readinto(self, b):
        n = len(b)
        data = _proc.read(self.fileno(), n) if self._drain is None else _proc.take(self._drain, n)
        b[:len(data)] = data
        return len(data)

    def write(self, b): return _proc.write(self.fileno(), bytes(b))

    def close(self):
        if not self.closed:
            super().close()
            _proc.close(self._fd)


def open_pipe(fd, mode, bufsize=-1):
    raw = Pipe(fd, mode)
    if bufsize == 0:
        return raw
    size = io.DEFAULT_BUFFER_SIZE if bufsize < 2 else bufsize
    return io.BufferedReader(raw, size) if "r" in mode else io.BufferedWriter(raw, size)


def _raw(f):
    while not isinstance(f, Pipe):
        f = f.buffer if hasattr(f, "buffer") else f.raw
    return f


def drain(f):
    r = _raw(f)
    if r._drain is None:
        r._drain = _proc.drain(r.fileno())


def drained(f, timeout): return _proc.drained(_raw(f)._drain, timeout)
