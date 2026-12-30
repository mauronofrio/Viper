"""Data encrypted in chunks (c2sp.org/chunked-encryption)."""
import _crypt
from cryptography.hazmat.bindings._rust._args import apart, buf, finalized, room
from cryptography.hazmat.bindings._rust.openssl.kdf import HKDFExpand

_CHUNK, _TAG, _SALT, _HEADER, _MOST = 16384, 16, 24, 56, 1 << 38


def _too_large(): return ValueError("Message exceeds the maximum chunked encryption length (2**38 chunks).")


def _no_tag():
    from cryptography.exceptions import InvalidTag
    return InvalidTag()


class _Chunks:
    """The chunks of a message, each with the nonce of its place."""
    __slots__ = ("commitment", "name", "key", "nonce", "count")

    def __init__(self, bits, key, salt, context):
        from cryptography.hazmat.primitives.hashes import SHA512
        n = bits // 8
        k = HKDFExpand(SHA512(), n + 44, b"c2sp.org/chunked-encryption@v1+AEAD_AES_%d_GCM\0" % bits + salt + context).derive(key)
        self.name, self.key, self.nonce, self.commitment, self.count = f"AES-{bits}-GCM", k[:n], int.from_bytes(k[n:n + 12], "big"), k[n + 12:], 0

    def check(self, n):
        if n > _MOST - self.count:
            raise _too_large()

    def run(self, encrypt, data):
        self.check(1)
        r = _crypt.aead(self.name, encrypt, self.key, (self.nonce ^ self.count).to_bytes(12, "big"), data, [], _TAG, False)
        self.count += 1
        if r is None:
            raise _no_tag()
        return r


class _Work:
    __slots__ = ("_left", "_chunks")
    _bits, _in, _out = 0, 0, 0

    def _start(self, key, context):
        key, context = buf(key, "key"), buf(context, "context")
        if len(key) != self._bits // 8:
            raise ValueError(f"key must be {self._bits // 8} bytes.")
        self._left = b""
        return key, context

    def _whole(self, encrypt, data):
        """The results of the chunks that are complete."""
        data = self._left + data
        n = len(data) // self._in
        self._chunks.check(n)
        r = [self._chunks.run(encrypt, data[i * self._in:(i + 1) * self._in]) for i in range(n)]
        self._left = data[n * self._in:]
        return b"".join(r)

    def update(self, data):
        data = buf(data)
        self._active()
        return self._update(data)

    def update_into(self, data, buf):
        return self._into(data, _bytes(data), room(buf))

    def _into(self, source, data, m):
        self._active()
        n = self._size(len(data))
        if len(m) < n:
            raise ValueError(f"buffer must be at least {n} bytes")
        apart(source, m)
        try:
            r = self._update(data)
        except Exception:
            self._failed(m, n)
            raise
        m[:n] = r
        return n


_bytes = buf


class _Encryptor(_Work):
    __slots__ = ("_header",)
    _in, _out = _CHUNK, _CHUNK + _TAG

    def __init__(self, key, context):
        key, context = self._start(key, context)
        salt = _crypt.random(_SALT)
        self._chunks = _Chunks(self._bits, key, salt, context)
        self._header = salt + self._chunks.commitment

    def _active(self):
        if self._chunks is None:
            raise finalized()

    def _size(self, n): return len(self._header) + (len(self._left) + n) // _CHUNK * self._out

    def _failed(self, m, n): pass

    def _update(self, data):
        r = self._header + self._whole(True, data)
        self._header = b""
        return r

    def finalize(self):
        self._active()
        c, self._chunks = self._chunks, None
        return self._header + c.run(True, self._left)


class _Decryptor(_Work):
    __slots__ = ("_wait",)
    _in, _out = _CHUNK + _TAG, _CHUNK

    def __init__(self, key, context):
        self._wait = self._start(key, context)          # None after the header, False at the end
        self._chunks = None

    def _active(self):
        if self._wait is False:
            raise finalized()

    def _size(self, n):
        n += len(self._left)
        return (max(n - _HEADER, 0) if self._wait else n) // self._in * _CHUNK

    def _failed(self, m, n): m[:n] = bytes(n)

    def _update(self, data):
        try:
            if self._wait:
                data = self._left + data
                if len(data) < _HEADER:
                    self._left = data
                    return b""
                key, context = self._wait
                c = _Chunks(self._bits, key, data[:_SALT], context)
                if not _crypt.same(c.commitment, data[_SALT:_HEADER]):
                    raise _no_tag()
                self._chunks, self._wait, self._left, data = c, None, b"", data[_HEADER:]
            return self._whole(False, data)
        except Exception:
            self._wait = False
            raise

    def finalize(self):
        self._active()
        w, self._wait = self._wait, False
        if w or len(self._left) < _TAG:
            raise _no_tag()
        return self._chunks.run(False, self._left)


class Cobblestone128Encryptor(_Encryptor):
    __slots__ = ()
    _bits = 128

    @staticmethod
    def generate_key(): return _crypt.random(16)


class Cobblestone128Decryptor(_Decryptor):
    __slots__ = ()
    _bits = 128


class Cobblestone256Encryptor(_Encryptor):
    __slots__ = ()
    _bits = 256

    @staticmethod
    def generate_key(): return _crypt.random(32)


class Cobblestone256Decryptor(_Decryptor):
    __slots__ = ()
    _bits = 256
