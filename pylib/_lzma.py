import _lzmart

FORMAT_AUTO, FORMAT_XZ, FORMAT_ALONE, FORMAT_RAW = 0, 1, 2, 3
CHECK_NONE, CHECK_CRC32, CHECK_CRC64, CHECK_SHA256, CHECK_ID_MAX, CHECK_UNKNOWN = 0, 1, 4, 10, 15, 16
FILTER_LZMA1, FILTER_LZMA2, FILTER_DELTA = 0x4000000000000001, 0x21, 3
FILTER_X86, FILTER_POWERPC, FILTER_IA64, FILTER_ARM, FILTER_ARMTHUMB, FILTER_SPARC = 4, 5, 6, 7, 8, 9
MF_HC3, MF_HC4, MF_BT2, MF_BT3, MF_BT4 = 3, 4, 0x12, 0x13, 0x14
MODE_FAST, MODE_NORMAL = 1, 2
PRESET_DEFAULT, PRESET_EXTREME = 6, 1 << 31
_OPTIONS = "preset", "dict_size", "lc", "lp", "pb", "mode", "nice_len", "mf", "depth"
_ERRORS = {2: "Unsupported integrity check", 6: "Memory usage limit exceeded", 7: "Input format not supported by decoder",
           8: "Invalid or unsupported options", 9: "Corrupt input data", 10: "Insufficient buffer space", 11: "Internal error"}


class LZMAError(Exception):
    """Call to liblzma failed."""


def _check(r, preset=None):
    if isinstance(r, int):
        if r == 5:
            raise MemoryError()
        raise LZMAError(f"Invalid compression preset: {preset}" if r == -1 else _ERRORS.get(r, f"Unrecognized error from liblzma: {r}"))
    return r


def _data(d):
    if isinstance(d, str):
        raise TypeError("a bytes-like object is required, not 'str'")
    return bytes(memoryview(d))


def _filter(spec):
    if not hasattr(spec, "keys") or not hasattr(spec, "__getitem__"):
        raise TypeError("Filter specifier must be a dict or dict-like object")
    if "id" not in spec:
        raise ValueError('Filter specifier must have an "id" entry')
    n = spec["id"]
    if n in (FILTER_LZMA1, FILTER_LZMA2):
        names, kind = _OPTIONS, "LZMA"
    elif n == FILTER_DELTA:
        names, kind = ("dist",), "delta"
    elif 4 <= n <= 9:
        names, kind = ("start_offset",), "BCJ"
    else:
        raise ValueError(f"Invalid filter ID: {n}")
    if any(k != "id" and k not in names for k in spec.keys()):
        raise ValueError(f"Invalid filter specifier for {kind} filter")
    out = [spec[k] if k in spec else None for k in names]
    for k, v in zip(names, out):
        if v is not None and not 0 <= v < 1 << 32:
            raise OverflowError("Value too large for uint32_t type" if v > 0 else "can't convert negative value to unsigned int")
    if kind == "LZMA" and out[0] is None:
        out[0] = PRESET_DEFAULT
    return (n, *out)


def _chain(filters):
    if len(filters) > 4:
        raise ValueError("Too many filters - liblzma supports a maximum of 4")
    return [_filter(filters[i]) for i in range(len(filters))]


def _preset(chain): return next((f[1] for f in chain or () if f[0] in (FILTER_LZMA1, FILTER_LZMA2)), None)


class LZMACompressor:
    def __init__(self, format=FORMAT_XZ, check=-1, preset=None, filters=None):
        if preset is not None and filters is not None:
            raise ValueError("Cannot specify both preset and filter chain")
        if preset is None:
            preset = PRESET_DEFAULT
        if format != FORMAT_XZ and check not in (-1, CHECK_NONE):
            raise ValueError("Integrity checks are only supported by FORMAT_XZ")
        chain = None
        if format == FORMAT_XZ:
            if check == -1:
                check = CHECK_CRC64
            if filters is not None:
                chain = _chain(filters)
        elif format == FORMAT_ALONE:
            if filters is not None:
                chain = _chain(filters)
                if len(chain) != 1 or chain[0][0] != FILTER_LZMA1:
                    raise ValueError("Invalid filter chain for FORMAT_ALONE - must be a single LZMA1 filter")
        elif format == FORMAT_RAW:
            if filters is None:
                raise ValueError("Must specify filters for FORMAT_RAW")
            chain = _chain(filters)
        else:
            raise ValueError(f"Invalid container format: {format}")
        self._h = _check(_lzmart.encoder(format, max(check, 0), preset, chain), preset if chain is None else _preset(chain))
        self._flushed = False

    def _run(self, data, finish):
        code, out, rest, room, check = _lzmart.run(self._h, data, finish, -1)
        if code > 1:
            _check(code)
        return out

    def compress(self, data, /):
        data = _data(data)
        if self._flushed:
            raise ValueError("Compressor has been flushed")
        return self._run(data, False)

    def flush(self):
        if self._flushed:
            raise ValueError("Repeated call to flush()")
        self._flushed = True
        return self._run(b"", True)

    def __reduce__(self): raise TypeError(f"cannot pickle {type(self).__name__!r} object")


class LZMADecompressor:
    def __init__(self, format=FORMAT_AUTO, memlimit=None, filters=None):
        if memlimit is not None and format == FORMAT_RAW:
            raise ValueError("Cannot specify memory limit with FORMAT_RAW")
        if format == FORMAT_RAW and filters is None:
            raise ValueError("Must specify filters for FORMAT_RAW")
        if format != FORMAT_RAW and filters is not None:
            raise ValueError("Cannot specify filters except with FORMAT_RAW")
        if format not in (FORMAT_AUTO, FORMAT_XZ, FORMAT_ALONE, FORMAT_RAW):
            raise ValueError(f"Invalid container format: {format}")
        chain = None if filters is None else _chain(filters)
        self._h, self._in = _check(_lzmart.decoder(format, memlimit, chain), _preset(chain)), b""
        self.check = CHECK_NONE if format in (FORMAT_ALONE, FORMAT_RAW) else CHECK_UNKNOWN
        self.eof, self.needs_input, self.unused_data = False, True, b""

    def decompress(self, data, max_length=-1):
        data = _data(data)
        if self.eof:
            raise EOFError("Already at end of stream")
        code, out, rest, room, self.check = _lzmart.run(self._h, self._in + data if self._in else data, False, max_length)
        if code > 1:
            _check(code)
        self.eof = code == 1
        if self.eof:
            self.needs_input, self._in, self.unused_data = False, b"", rest
        else:
            self.needs_input, self._in = not rest and room, rest
        return out

    def __reduce__(self): raise TypeError(f"cannot pickle {type(self).__name__!r} object")


def is_check_supported(check_id, /): return _lzmart.check_supported(check_id)
def _encode_filter_properties(filter, /):
    f = _filter(filter)
    return _check(_lzmart.encode_properties([f]), _preset([f]))


def _decode_filter_properties(filter_id, encoded_props, /):
    r = _check(_lzmart.decode_properties(filter_id, _data(encoded_props)))
    out = {"id": filter_id}
    if r is not None:
        if filter_id == FILTER_LZMA1:
            out.update(lc=r[1], lp=r[2], pb=r[3], dict_size=r[0])
        elif filter_id == FILTER_LZMA2:
            out["dict_size"] = r[0]
        else:
            out["dist" if filter_id == FILTER_DELTA else "start_offset"] = r[0]
    return out
