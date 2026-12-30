import _crypt
from cryptography.hazmat.bindings._rust._args import buf


def _key(k):
    if len(k) not in (16, 24, 32):
        raise ValueError("The wrapping key must be a valid AES key length")


def _invalid(*message):
    from cryptography.hazmat.primitives.keywrap import InvalidUnwrap
    return InvalidUnwrap(*message)


def aes_key_wrap(wrapping_key, key_to_wrap, backend=None):
    k, r = buf(wrapping_key, "wrapping_key"), buf(key_to_wrap, "key_to_wrap")
    _key(k)
    if len(r) < 16:
        raise ValueError("The key to wrap must be at least 16 bytes")
    if len(r) % 8:
        raise ValueError("The key to wrap must be a multiple of 8 bytes")
    return _crypt.wrap(True, k, b"\xa6" * 8, r)


def aes_key_unwrap(wrapping_key, wrapped_key, backend=None):
    k, r = buf(wrapping_key, "wrapping_key"), buf(wrapped_key, "wrapped_key")
    if len(r) < 24:
        raise _invalid("Must be at least 24 bytes")
    if len(r) % 8:
        raise _invalid("The wrapped key must be a multiple of 8 bytes")
    _key(k)
    r = _crypt.wrap(False, k, r[:8], r[8:])
    if not _crypt.same(r[:8], b"\xa6" * 8):
        raise _invalid()
    return r[8:]


def aes_key_wrap_with_padding(wrapping_key, key_to_wrap, backend=None):
    k, r = buf(wrapping_key, "wrapping_key"), buf(key_to_wrap, "key_to_wrap")
    _key(k)
    if not 0 < len(r) < 1 << 32:
        raise ValueError("key_to_wrap must be between 1 and 2^32 bytes")
    return _crypt.wrap(True, k, b"\xa6\x59\x59\xa6" + len(r).to_bytes(4, "big"), r + bytes(-len(r) % 8))


def aes_key_unwrap_with_padding(wrapping_key, wrapped_key, backend=None):
    k, r = buf(wrapping_key, "wrapping_key"), buf(wrapped_key, "wrapped_key")
    if len(r) < 16:
        raise _invalid("Must be at least 16 bytes")
    if len(r) % 8:
        raise _invalid("The wrapped key must be a multiple of 8 bytes")
    _key(k)
    r = _crypt.wrap(False, k, r[:8], r[8:])
    size, room = int.from_bytes(r[4:8], "big"), len(r) - 8
    if not (_crypt.same(r[:4], b"\xa6\x59\x59\xa6") and room - 8 < size <= room) or not _crypt.same(r[8 + size:], bytes(room - size)):
        raise _invalid()
    return r[8:8 + size]
