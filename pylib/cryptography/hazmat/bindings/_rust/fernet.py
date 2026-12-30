import base64
import time

import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact, number, _note

_VALUES = {c: i for i, c in enumerate(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")}


def _invalid():
    from cryptography.fernet import InvalidToken
    return InvalidToken()


def _decode(b):
    """URL-safe base64, with or without padding; None: not valid."""
    b = b.translate(None, b" \t\n\r\x0c")
    s = b.rstrip(b"=")
    if len(b) - len(s) > (-len(s) % 4) or len(s) % 4 == 1 or s.translate(None, bytes(_VALUES)):
        return None
    return base64.urlsafe_b64decode(s + b"=" * (-len(s) % 4))


def _token(token):
    if isinstance(token, str):
        d = _decode(token.encode())
    elif isinstance(token, bytes):
        d = _decode(token)
    else:
        raise TypeError("token must be bytes or str")
    if d is None or len(d) < 9 or d[0] != 0x80:
        raise _invalid()
    return int.from_bytes(d[1:9], "big"), d


def _limits(ttl, now=None):
    return None if ttl is None else (number(ttl, "ttl", signed=True), int(time.time()) if now is None else now)


def _at(ttl, now):
    now = number(now, "current_time", signed=True)
    if ttl is None:
        raise ValueError("decrypt_at_time() can only be used with a non-None ttl")
    return _limits(ttl, now)


class Fernet:
    def __init__(self, key, backend=None):
        k = _decode(key.encode() if isinstance(key, str) else buf(key, None))
        if k is None or len(k) != 32:
            raise ValueError("Fernet key must be 32 url-safe base64-encoded bytes.")
        self.__sign, self.__key = k[:16], k[16:]

    @classmethod
    def generate_key(cls): return base64.urlsafe_b64encode(_crypt.random(32))

    def __mac(self, data):
        c = _crypt.mac("HMAC", "sha256", self.__sign)
        _crypt.mac_update(c, data)
        return _crypt.mac_end(c)

    def _seal(self, data, now, iv):
        n = 16 - len(data) % 16
        c = _crypt.cipher("AES-128-CBC", True, self.__key, iv)
        d = b"\x80" + now.to_bytes(8, "big") + iv + _crypt.cipher_update(c, data + bytes([n]) * n)
        return base64.urlsafe_b64encode(d + self.__mac(d))

    def _verify(self, d):
        n = max(len(d) - 32, 0)
        if not _crypt.same(self.__mac(d[:n]), d[n:]):
            raise _invalid()

    def _open(self, d, stamp, limits):
        if limits is not None and (stamp + limits[0] < limits[1] or limits[1] + 60 < stamp):
            raise _invalid()
        self._verify(d)
        b = d[25:-32]
        r = _crypt.cipher_update(_crypt.cipher("AES-128-CBC", False, self.__key, d[9:25]), b) if b and not len(b) % 16 and len(d) >= 57 else None
        if not r or not 0 < r[-1] <= 16 or r[-r[-1]:] != bytes([r[-1]]) * r[-1]:
            raise _invalid()
        return r[:-r[-1]]

    def encrypt(self, data): return self._seal(buf(data), int(time.time()), _crypt.random(16))

    def encrypt_at_time(self, data, current_time): return self._seal(buf(data), number(current_time, "current_time"), _crypt.random(16))

    def _encrypt_from_parts(self, data, current_time, iv):
        if len(iv) != 16:
            raise _note(ValueError(f"expected a sequence of length 16 (got {len(iv)})"), "iv")
        return self._seal(buf(data), number(current_time, "current_time"), bytes(iv))

    def decrypt(self, token, ttl=None):
        limits = _limits(ttl)
        stamp, d = _token(token)
        return self._open(d, stamp, limits)

    def decrypt_at_time(self, token, ttl, current_time):
        limits = _at(ttl, current_time)
        stamp, d = _token(token)
        return self._open(d, stamp, limits)

    def extract_timestamp(self, token):
        stamp, d = _token(token)
        self._verify(d)
        return stamp

    @staticmethod
    def _get_unverified_token_data(token): return _token(token)


class MultiFernet:
    def __init__(self, fernets):
        self.__all = [exact(f, None, Fernet) for f in fernets]
        if not self.__all:
            raise ValueError("MultiFernet requires at least one Fernet instance")

    def encrypt(self, msg): return self.__all[0].encrypt(msg)

    def encrypt_at_time(self, msg, current_time): return self.__all[0].encrypt_at_time(msg, current_time)

    def __open(self, msg, limits):
        stamp, d = _token(msg)
        wrong = type(_invalid())
        for f in self.__all:
            try:
                return stamp, f._open(d, stamp, limits)
            except wrong:
                pass
        raise _invalid()

    def rotate(self, msg):
        stamp, r = self.__open(msg, None)
        return self.__all[0]._seal(r, stamp, _crypt.random(16))

    def decrypt(self, msg, ttl=None): return self.__open(msg, _limits(ttl))[1]

    def decrypt_at_time(self, msg, ttl, current_time): return self.__open(msg, _at(ttl, current_time))[1]

    def extract_timestamp(self, msg):
        stamp, d = _token(msg)
        wrong = type(_invalid())
        for f in self.__all:
            try:
                f._verify(d)
                return stamp
            except wrong:
                pass
        raise _invalid()
