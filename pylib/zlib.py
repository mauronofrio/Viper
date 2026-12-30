import _viper
from _operator import index as _index
import _zlib

DEFLATED, MAX_WBITS, DEF_MEM_LEVEL, DEF_BUF_SIZE = 8, 15, 8, 16384
Z_NO_COMPRESSION, Z_BEST_SPEED, Z_BEST_COMPRESSION, Z_DEFAULT_COMPRESSION = 0, 1, 9, -1
Z_DEFAULT_STRATEGY, Z_FILTERED, Z_HUFFMAN_ONLY, Z_RLE, Z_FIXED = 0, 1, 2, 3, 4
Z_NO_FLUSH, Z_PARTIAL_FLUSH, Z_SYNC_FLUSH, Z_FULL_FLUSH, Z_FINISH, Z_BLOCK, Z_TREES = 0, 1, 2, 3, 4, 5, 6
ZLIB_VERSION = ZLIB_RUNTIME_VERSION = _zlib.version
_OK, _END, _BUF = 0, 1, -5


class error(Exception): pass


def _fail(code, msg, what):
    msg = msg or {-5: "incomplete or truncated stream", -2: "inconsistent stream state", -3: "invalid input data"}.get(code)
    raise error(f"Error {code} while {what}" + (f": {msg}" if msg else ""))


def _open(h):
    if isinstance(h, int):
        if h == -2:
            raise ValueError("Invalid initialization option")
        raise error(f"Error {h} while preparing a stream")
    return h


def _bytes(d):
    return _viper.buffer(d)


def crc32(data, value=0, /): return _zlib.crc32(_bytes(data), _index(value) & 0xFFFFFFFF)
def adler32(data, value=1, /): return _zlib.adler32(_bytes(data), _index(value) & 0xFFFFFFFF)


def compress(data, /, level=-1, wbits=MAX_WBITS):
    h = _zlib.deflater(level, DEFLATED, wbits, DEF_MEM_LEVEL, 0, None)
    if isinstance(h, int):
        raise error("Bad compression level")
    code, msg, out, rest = _zlib.run(h, _bytes(data), Z_FINISH, 0)
    if code != _END:
        _fail(code, msg, "compressing data")
    return out


def decompress(data, /, wbits=MAX_WBITS, bufsize=DEF_BUF_SIZE):
    data = _bytes(data)
    h = _zlib.inflater(wbits, None)
    if isinstance(h, int):
        _fail(h, "", "preparing to decompress data")
    code, msg, out, rest = _zlib.run(h, data, Z_SYNC_FLUSH, 0)
    if code != _END:
        _fail(_BUF if code == _OK else code, msg if code not in (_OK, _BUF) else "", "decompressing data")
    return out


def _copy(h):
    if h is None:
        raise ValueError("Inconsistent stream state")
    return _open(_zlib.copy(h))


class _Compress:
    def __init__(self, h): self._h = h

    def compress(self, data, /):
        if self._h is None:
            _fail(-2, "", "compressing data")
        code, msg, out, rest = _zlib.run(self._h, _bytes(data), Z_NO_FLUSH, 0)
        if code not in (_OK, _BUF):
            _fail(code, msg, "compressing data")
        return out

    def flush(self, mode=Z_FINISH, /):
        if mode == Z_NO_FLUSH:
            return b""
        if self._h is None:
            _fail(-2, "", "flushing")
        code, msg, out, rest = _zlib.run(self._h, b"", mode, 0)
        if code not in (_OK, _BUF, _END):
            _fail(code, msg, "flushing")
        if code == _END and mode == Z_FINISH:
            self._h = None
        return out

    def copy(self): return _Compress(_copy(self._h))
    __copy__ = copy
    def __deepcopy__(self, memo, /): return self.copy()


class _Decompress:
    def __init__(self, h): self._h, self.unused_data, self.unconsumed_tail, self.eof = h, b"", b"", False

    def decompress(self, data, /, max_length=0):
        max_length = _index(max_length)
        if max_length < 0:
            raise ValueError("max_length must be non-negative")
        if self._h is None:
            _fail(-2, "", "decompressing data")
        return self._run(_bytes(data), max_length)

    def _run(self, data, limit):
        code, msg, out, rest = _zlib.run(self._h, data, Z_SYNC_FLUSH, limit)
        if code not in (_OK, _BUF, _END):
            _fail(code, msg or "", "decompressing data" if msg is not None else "setting zdict")
        if code == _END:
            self.eof, self.unconsumed_tail = True, b""
            self.unused_data += rest
        else:
            self.unconsumed_tail = rest
        return out

    def flush(self, length=DEF_BUF_SIZE, /):
        if _index(length) <= 0:
            raise ValueError("length must be greater than zero")
        out = b"" if self.eof else self._run(self.unconsumed_tail, 0)
        if self.eof:
            self._h = None
        return out

    def copy(self):
        d = _Decompress(_copy(self._h))
        d.unused_data, d.unconsumed_tail, d.eof = self.unused_data, self.unconsumed_tail, self.eof
        return d
    __copy__ = copy
    def __deepcopy__(self, memo, /): return self.copy()


class _ZlibDecompressor:
    """Used by gzip: keeps unread input itself."""
    def __init__(self, wbits=MAX_WBITS, zdict=None):
        self._h, self._in = _open(_zlib.inflater(_index(wbits), None if zdict is None else _bytes(zdict))), b""
        self.eof, self.needs_input, self.unused_data = False, True, b""

    def decompress(self, data, max_length=-1):
        if self.eof:
            raise EOFError("End of stream already reached")
        if max_length == 0:
            self._in += _bytes(data)
            return b""
        code, msg, out, rest = _zlib.run(self._h, self._in + _bytes(data), Z_SYNC_FLUSH, max(max_length, 0))
        if code not in (_OK, _BUF, _END):
            _fail(code, msg or "", "decompressing data" if msg is not None else "setting zdict")
        self.eof = code == _END
        self._in = b"" if self.eof else rest
        if self.eof:
            self.unused_data = rest
        self.needs_input = not self.eof and not rest and not (max_length > 0 and len(out) == max_length)
        return out


def compressobj(level=-1, method=DEFLATED, wbits=MAX_WBITS, memLevel=DEF_MEM_LEVEL, strategy=Z_DEFAULT_STRATEGY, zdict=None):
    return _Compress(_open(_zlib.deflater(level, method, wbits, memLevel, strategy, None if zdict is None else _bytes(zdict))))


def decompressobj(wbits=MAX_WBITS, zdict=b""):
    return _Decompress(_open(_zlib.inflater(wbits, _bytes(zdict) or None)))
