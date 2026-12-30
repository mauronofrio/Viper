import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust._args import buf
from cryptography.hazmat.bindings._rust._pkey import Private, Public
from cryptography.hazmat.bindings._rust._serial import Encoding, PrivateFormat


class _Private(Private):
    __slots__ = ()
    _other = None

    @classmethod
    def load(cls, data):
        h = _ckeys.seed(cls._kind, buf(data))
        if h is None:
            raise ValueError(f"An {cls._kind} seed is 64 bytes long")
        return cls.new(h)

    def public_key(self): return self._other.new(_ckeys.raw(self._kind, False, _ckeys.raw_bytes(self._h, False)))

    def private_bytes_raw(self): return _ckeys.seed_bytes(self._h)

    def private_bytes(self, encoding, format, encryption_algorithm):
        from cryptography.hazmat.primitives._serialization import NoEncryption
        if encoding is Encoding.Raw and format is PrivateFormat.Raw and isinstance(encryption_algorithm, NoEncryption):
            return self.private_bytes_raw()
        return super().private_bytes(encoding, format, encryption_algorithm)

    def decapsulate(self, ciphertext):
        r = _ckeys.decapsulate(self._h, buf(ciphertext, "ciphertext"))
        if r is None:
            raise ValueError(f"Invalid {self._kind} ciphertext")
        return r


class _Public(Public):
    __slots__ = ()
    _is_raw, _size = True, 0

    @classmethod
    def load(cls, data):
        h = _ckeys.raw(cls._kind, False, buf(data))
        if h is None:
            raise ValueError(f"An {cls._kind} public key is {cls._size} bytes long")
        return cls.new(h)

    def public_bytes_raw(self): return _ckeys.raw_bytes(self._h, False)

    def encapsulate(self):
        r = _ckeys.encapsulate(self._h)
        if r is None:
            raise ValueError(f"{self._kind} encapsulation failed")
        return r


class MLKEM768PublicKey(_Public):
    __slots__ = ()
    _kind, _size = "ML-KEM-768", 1184


class MLKEM768PrivateKey(_Private):
    __slots__ = ()
    _kind, _other = "ML-KEM-768", MLKEM768PublicKey


class MLKEM1024PublicKey(_Public):
    __slots__ = ()
    _kind, _size = "ML-KEM-1024", 1568


class MLKEM1024PrivateKey(_Private):
    __slots__ = ()
    _kind, _other = "ML-KEM-1024", MLKEM1024PublicKey


_classes = {"ML-KEM-768": (MLKEM768PrivateKey, MLKEM768PublicKey), "ML-KEM-1024": (MLKEM1024PrivateKey, MLKEM1024PublicKey)}


def _private(kind, h, curve=None, skip=False): return _classes[kind][0].new(h)


def _public(kind, h, curve=None): return _classes[kind][1].new(h)


def generate_mlkem768_key(): return MLKEM768PrivateKey.load(_crypt.random(64))


def from_mlkem768_seed_bytes(data): return MLKEM768PrivateKey.load(data)


def from_mlkem768_public_bytes(data): return MLKEM768PublicKey.load(data)


def generate_mlkem1024_key(): return MLKEM1024PrivateKey.load(_crypt.random(64))


def from_mlkem1024_seed_bytes(data): return MLKEM1024PrivateKey.load(data)


def from_mlkem1024_public_bytes(data): return MLKEM1024PublicKey.load(data)
