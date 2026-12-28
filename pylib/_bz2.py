import _bz2rt


def _run(h, data, finish, limit):
    code, out, rest, room = _bz2rt.run(h, data, finish, limit)
    if code == -2:
        raise ValueError("Internal error - invalid parameters passed to libbzip2")
    if code == -3:
        raise MemoryError()
    if code in (-4, -5):
        raise OSError("Invalid data stream")
    if code < 0:
        raise RuntimeError("Internal error - Invalid sequence of commands sent to libbzip2" if code == -1 else f"Unrecognized error from libbzip2: {code}")
    return code == 4, out, rest, room


def _data(d):
    if isinstance(d, str):
        raise TypeError("a bytes-like object is required, not 'str'")
    return bytes(memoryview(d))


class BZ2Compressor:
    def __init__(self, compresslevel=9, /):
        if not 1 <= compresslevel <= 9:
            raise ValueError("compresslevel must be between 1 and 9")
        self._h, self._flushed = _bz2rt.open(compresslevel), False
        if isinstance(self._h, int):
            raise MemoryError()

    def compress(self, data, /):
        data = _data(data)
        if self._flushed:
            raise ValueError("Compressor has been flushed")
        return _run(self._h, data, False, -1)[1]

    def flush(self):
        if self._flushed:
            raise ValueError("Repeated call to flush()")
        self._flushed = True
        return _run(self._h, b"", True, -1)[1]

    def __reduce__(self): raise TypeError(f"cannot pickle {type(self).__name__!r} object")


class BZ2Decompressor:
    def __init__(self):
        self._h, self._in = _bz2rt.open(0), b""
        self.eof, self.needs_input, self.unused_data = False, True, b""
        if isinstance(self._h, int):
            raise MemoryError()

    def decompress(self, data, max_length=-1):
        data = _data(data)
        if self.eof:
            raise EOFError("End of stream already reached")
        self.eof, out, rest, room = _run(self._h, self._in + data if self._in else data, False, max_length)
        if self.eof:
            self.needs_input, self._in, self.unused_data = False, b"", rest
        else:
            self.needs_input, self._in = not rest, rest
        return out

    def __reduce__(self): raise TypeError(f"cannot pickle {type(self).__name__!r} object")
