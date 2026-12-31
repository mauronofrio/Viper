"""The compiled half of tiktoken: byte pair encoding is in C++ (ext_tik.cpp)."""
import sys

import _tik

__all__ = ["CoreBPE"]


class PanicException(BaseException):
    """What the original raises when its Rust code stops."""


PanicException.__module__ = "pyo3_runtime"


def _wrong(e, name):
    e.add_note(f"while processing '{name}'")
    return e


def _is(x, kind, name):
    if not isinstance(x, kind):
        raise _wrong(TypeError(f"'{type(x).__name__}' object is not an instance of '{kind.__name__}'"), name)
    return x


def _text(x, name):
    if not _tik.utf8(_is(x, str, name)):
        try:
            x.encode()                              # raises the right error
        except UnicodeEncodeError as e:
            raise _wrong(e, name)
    return x


def _rank(x, name):
    if not hasattr(type(x), "__index__"):
        raise _wrong(TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer"), name)
    n = x.__index__()
    if n < 0 and sys.platform == "win32":            # elsewhere a C long has room for it
        raise _wrong(OverflowError("can't convert negative int to unsigned"), name)
    if sys.platform != "win32" and not -1 << 63 <= n < 1 << 63:
        raise _wrong(OverflowError("Python int too large to convert to C long"), name)
    if n < 0 or n >> 32:
        raise _wrong(OverflowError("out of range integral type conversion attempted"), name)
    return n


def _ranks(d, kind, name):
    out = {}
    for k, v in _is(d, dict, name).items():
        if kind is bytes:
            if isinstance(k, str):
                raise _wrong(TypeError("Can't extract `str` to `Vec`"), name)
            k = bytes(k)
        else:
            _text(k, name)
        out[k] = _rank(v, name)
    return out


def _done(r):
    if type(r) is str:
        raise PanicException(r)
    return r


def _allowed(x):
    if not isinstance(x, (set, frozenset)):
        raise _wrong(TypeError(f"'{type(x).__name__}' object is not an instance of 'set'"), "allowed_special")
    return [_text(s, "allowed_special").encode() for s in x]


class TiktokenBuffer:
    """Tokens in an array of 32-bit numbers."""
    __slots__ = "_data",

    def __buffer__(self, flags):
        if flags & 1:
            raise BufferError("Object is not writable")
        return memoryview(self._data).cast("I")


class CoreBPE:
    __slots__ = "_core",

    def __new__(cls, encoder, special_tokens_encoder, pattern):
        core = None
        if type(encoder) is dict and type(special_tokens_encoder) is dict and isinstance(pattern, str):
            core = _tik.make(encoder, special_tokens_encoder, pattern)
        if core is None:
            core = _tik.make(_ranks(encoder, bytes, "encoder"), _ranks(special_tokens_encoder, str, "special_tokens_encoder"), _is(pattern, str, "pattern"))
        self = object.__new__(cls)
        object.__setattr__(self, "_core", _done(core))
        return self

    def __init_subclass__(cls):
        raise TypeError("type 'builtins.CoreBPE' is not an acceptable base type")

    def __setattr__(self, name, value):
        raise AttributeError(f"'builtins.CoreBPE' object has no attribute '{name}' and no __dict__ for setting new attributes")

    def __reduce_ex__(self, protocol):
        raise TypeError("cannot pickle 'builtins.CoreBPE' object")

    def encode_ordinary(self, text):
        return _done(_tik.encode(self._core, _text(text, "text"), None, False))

    def encode(self, text, allowed_special):
        return _done(_tik.encode(self._core, _text(text, "text"), _allowed(allowed_special), False))

    def encode_to_tiktoken_buffer(self, text, allowed_special):
        r = TiktokenBuffer()
        r._data = _done(_tik.encode(self._core, _text(text, "text"), _allowed(allowed_special), True))
        return r

    def _encode_bytes(self, bytes):
        return _done(_tik.encode_bytes(self._core, _is(bytes, _bytes, "bytes")))

    def encode_with_unstable(self, text, allowed_special):
        return _done(_tik.unstable(self._core, _text(text, "text"), _allowed(allowed_special)))

    def encode_single_token(self, piece):
        r = _tik.rank(self._core, _is(piece, bytes, "piece"))
        if r is None:
            raise KeyError(piece)
        return r

    def encode_single_piece(self, piece):
        return _done(_tik.piece(self._core, _is(piece, bytes, "piece")))

    def decode_bytes(self, tokens):
        r = _tik.decode(self._core, tokens) if type(tokens) is list or type(tokens) is tuple else None
        if r is None:
            if isinstance(tokens, str):
                raise _wrong(TypeError("Can't extract `str` to `Vec`"), "tokens")
            if not isinstance(tokens, _Sequence):
                raise _wrong(TypeError(f"'{type(tokens).__name__}' object is not an instance of 'Sequence'"), "tokens")
            r = _tik.decode(self._core, [_rank(x, "tokens") for x in tokens])
        if type(r) is int:
            raise KeyError(f"Invalid token for decoding: {r}")
        return r

    def decode_single_token_bytes(self, token):
        n = _rank(token, "token")
        r = _tik.token(self._core, n)
        if r is False:
            raise KeyError(str(n))
        return r

    def token_byte_values(self):
        return _tik.values(self._core)


from collections.abc import Sequence as _Sequence

_bytes = bytes
CoreBPE.__module__ = TiktokenBuffer.__module__ = "builtins"
