import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact, fill, fits, number, room, unsupported


def _short(data):
    if len(data) > 0x7FFFFFFF:
        raise OverflowError("Data or associated data too long. Max 2**31 - 1 bytes")


def _invalid():
    from cryptography.exceptions import InvalidTag
    return InvalidTag()


class _Aead:
    """Encryption with a tag at the end; each cipher says which keys and nonces it takes."""
    __slots__ = ("_key", "_cipher", "_tag")
    _ciphers = {}
    _nonce = 12, 12, "Nonce must be 12 bytes"
    _bits = 128, 192, 256, "bit_length must be 128, 192, or 256"
    _what = _bad_key = ""

    def __init__(self, key):
        b = buf(key, "key")
        c = self._ciphers.get(len(b))
        if c is None:
            raise ValueError(self._bad_key)
        if not _crypt.has_cipher(c):
            raise unsupported(f"{self._what} is not supported by this version of OpenSSL", "UNSUPPORTED_CIPHER")
        self._key, self._cipher, self._tag = b, c, 16

    @classmethod
    def _generate(cls, bit_length):
        *sizes, message = cls._bits
        if number(bit_length, "bit_length") not in sizes:
            raise ValueError(message)
        return _crypt.random(bit_length // 8)

    def _check(self, nonce, size):
        low, high, message = self._nonce
        if not low <= len(nonce) <= high:
            raise ValueError(message)

    def _args(self, nonce, data, aad): return buf(nonce, "nonce"), buf(data), [] if aad is None else [buf(aad, "associated_data")]

    def _seal(self, nonce, data, aad, m, source=b""):
        _short(data)
        self._check(nonce, len(data))
        if m is not None:
            fits(m, len(data) + self._tag, source)
        for x in aad:
            _short(x)
        return _crypt.aead(self._cipher, True, self._key, nonce, data, aad, self._tag, False)

    def _open(self, nonce, data, aad, m, source=b""):
        self._check(nonce, 0)
        n = len(data) - self._tag
        if n < 0:
            raise _invalid()
        self._check(nonce, n)
        if m is not None:
            fits(m, n, source)
        for x in aad:
            _short(x)
        r = _crypt.aead(self._cipher, False, self._key, nonce, data, aad, self._tag, False)
        if r is None:
            if m is not None:
                m[:] = bytes(n)
            raise _invalid()
        return r

    def encrypt(self, nonce, data, associated_data): return self._seal(*self._args(nonce, data, associated_data), None)

    def encrypt_into(self, nonce, data, associated_data, buf):
        nonce, given, aad = self._args(nonce, data, associated_data)
        m = room(buf)
        return fill(m, self._seal(nonce, given, aad, m, data), len(m))

    def decrypt(self, nonce, data, associated_data): return self._open(*self._args(nonce, data, associated_data), None)

    def decrypt_into(self, nonce, data, associated_data, buf):
        nonce, given, aad = self._args(nonce, data, associated_data)
        m = room(buf)
        return fill(m, self._open(nonce, given, aad, m, data), len(m))


class ChaCha20Poly1305(_Aead):
    __slots__ = ()
    _ciphers = {32: "ChaCha20-Poly1305"}
    _bad_key = "ChaCha20Poly1305 key must be 32 bytes."
    _what = "ChaCha20Poly1305"

    @staticmethod
    def generate_key(): return _crypt.random(32)


class AESGCM(_Aead):
    __slots__ = ()
    _ciphers = {16: "AES-128-GCM", 24: "AES-192-GCM", 32: "AES-256-GCM"}
    _nonce = 8, 128, "Nonce must be between 8 and 128 bytes"
    _bad_key = "AESGCM key must be 128, 192, or 256 bits."

    @staticmethod
    def generate_key(bit_length): return AESGCM._generate(bit_length)


class AESCCM(_Aead):
    __slots__ = ()
    _ciphers = {16: "AES-128-CCM", 24: "AES-192-CCM", 32: "AES-256-CCM"}
    _nonce = 7, 13, "Nonce must be between 7 and 13 bytes"
    _bad_key = "AESCCM key must be 128, 192, or 256 bits."

    def __init__(self, key, tag_length=None):
        super().__init__(key)
        if tag_length is not None:
            if number(tag_length, "tag_length") not in (4, 6, 8, 10, 12, 14, 16):
                raise ValueError("Invalid tag_length")
            self._tag = tag_length

    def _check(self, nonce, size):
        super()._check(nonce, size)
        if size > 1 << 8 * (15 - len(nonce)):
            raise ValueError("Data too long for nonce")

    @staticmethod
    def generate_key(bit_length): return AESCCM._generate(bit_length)


class AESOCB3(_Aead):
    __slots__ = ()
    _ciphers = {16: "AES-128-OCB", 24: "AES-192-OCB", 32: "AES-256-OCB"}
    _nonce = 12, 15, "Nonce must be between 12 and 15 bytes"
    _bad_key = "AESOCB3 key must be 128, 192, or 256 bits."
    _what = "AES-OCB3"

    @staticmethod
    def generate_key(bit_length): return AESOCB3._generate(bit_length)


class AESGCMSIV(_Aead):
    __slots__ = ()
    _ciphers = {16: "AES-128-GCM-SIV", 24: "AES-192-GCM-SIV", 32: "AES-256-GCM-SIV"}
    _nonce = 12, 12, "Nonce must be 12 bytes long"
    _bad_key = "AES-GCM-SIV key must be 128, 192 or 256 bits."
    _what = "AES-GCM-SIV"

    def _seal(self, nonce, data, aad, m, source=b""):
        _some(data)
        return super()._seal(nonce, data, aad, m, source)

    @staticmethod
    def generate_key(bit_length): return AESGCMSIV._generate(bit_length)


def _some(data):
    if not data and _crypt.version()[0] < 0x30500000:
        raise ValueError("data must not be zero length")


class AESSIV:
    __slots__ = ("_key", "_cipher")

    def __init__(self, key):
        b = buf(key, "key")
        c = {32: "AES-128-SIV", 48: "AES-192-SIV", 64: "AES-256-SIV"}.get(len(b))
        if c is None:
            raise ValueError("AESSIV key must be 256, 384, or 512 bits.")
        self._key, self._cipher = b, c

    @staticmethod
    def generate_key(bit_length):
        if number(bit_length, "bit_length") not in (256, 384, 512):
            raise ValueError("bit_length must be 256, 384, or 512")
        return _crypt.random(bit_length // 8)

    def _run(self, encrypt, data, aad, m):
        source, data, aad = data, buf(data), exact(aad, "associated_data", list, True)
        size = len(data) + (16 if encrypt else -16)
        if encrypt:
            _some(data)
            _short(data)
        elif size < 0:
            raise _invalid()
        if m is not None:
            fits(m, size, source)
        parts = [buf(x, None) for x in aad or ()]
        for x in parts:
            _short(x)
        r = _crypt.aead(self._cipher, encrypt, self._key, None, data, parts, 16, True)
        if r is None:
            if m is not None:
                m[:] = bytes(size)
            raise _invalid()
        return r if m is None else fill(m, r, size)

    def encrypt(self, data, associated_data): return self._run(True, data, associated_data, None)

    def encrypt_into(self, data, associated_data, buf): return self._run(True, data, associated_data, room(buf))

    def decrypt(self, data, associated_data): return self._run(False, data, associated_data, None)

    def decrypt_into(self, data, associated_data, buf): return self._run(False, data, associated_data, room(buf))
