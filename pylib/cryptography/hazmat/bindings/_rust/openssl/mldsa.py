import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust._args import buf, finalized
from cryptography.hazmat.bindings._rust._pkey import Private, Public, invalid_signature
from cryptography.hazmat.bindings._rust._serial import Encoding, PrivateFormat



def _context(c):
    c = b"" if c is None else buf(c, "context")
    if len(c) > 255:
        raise ValueError("Context must be at most 255 bytes")
    return c


def _mu(m):
    m = buf(m, "mu")
    if len(m) != 64:
        raise ValueError("mu must be 64 bytes")
    return m


class _Private(Private):
    __slots__ = ()
    _other = None

    @classmethod
    def load(cls, data):
        h = _ckeys.seed(cls._kind, buf(data))
        if h is None:
            raise ValueError(f"An {cls._kind} seed is 32 bytes long")
        return cls.new(h)

    def public_key(self): return self._other.new(_ckeys.raw(self._kind, False, _ckeys.raw_bytes(self._h, False)))

    def private_bytes_raw(self): return _ckeys.seed_bytes(self._h)

    def private_bytes(self, encoding, format, encryption_algorithm):
        from cryptography.hazmat.primitives._serialization import NoEncryption
        if encoding is Encoding.Raw and format is PrivateFormat.Raw and isinstance(encryption_algorithm, NoEncryption):
            return self.private_bytes_raw()
        return super().private_bytes(encoding, format, encryption_algorithm)

    def sign(self, data, context=None):
        data, context = buf(data), _context(context)
        return _ckeys.sign_message(self._h, data, context, False)

    def sign_mu(self, mu): return _ckeys.sign_message(self._h, _mu(mu), None, True)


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

    def verify(self, signature, data, context=None):
        signature, data, context = buf(signature, "signature"), buf(data), _context(context)
        if not _ckeys.verify_message(self._h, signature, data, context, False):
            raise invalid_signature()

    def verify_mu(self, signature, mu):
        signature = buf(signature, "signature")
        if not _ckeys.verify_message(self._h, signature, _mu(mu), None, True):
            raise invalid_signature()


class MLDSA44PublicKey(_Public):
    __slots__ = ()
    _kind, _size = "ML-DSA-44", 1312


class MLDSA44PrivateKey(_Private):
    __slots__ = ()
    _kind, _other = "ML-DSA-44", MLDSA44PublicKey


class MLDSA65PublicKey(_Public):
    __slots__ = ()
    _kind, _size = "ML-DSA-65", 1952


class MLDSA65PrivateKey(_Private):
    __slots__ = ()
    _kind, _other = "ML-DSA-65", MLDSA65PublicKey


class MLDSA87PublicKey(_Public):
    __slots__ = ()
    _kind, _size = "ML-DSA-87", 2592


class MLDSA87PrivateKey(_Private):
    __slots__ = ()
    _kind, _other = "ML-DSA-87", MLDSA87PublicKey


_classes = {"ML-DSA-44": (MLDSA44PrivateKey, MLDSA44PublicKey), "ML-DSA-65": (MLDSA65PrivateKey, MLDSA65PublicKey), "ML-DSA-87": (MLDSA87PrivateKey, MLDSA87PublicKey)}


def _private(kind, h, curve=None, skip=False): return _classes[kind][0].new(h)


def _public(kind, h, curve=None): return _classes[kind][1].new(h)


def generate_mldsa44_key(): return MLDSA44PrivateKey.load(_crypt.random(32))


def from_mldsa44_seed_bytes(data): return MLDSA44PrivateKey.load(data)


def from_mldsa44_public_bytes(data): return MLDSA44PublicKey.load(data)


def generate_mldsa65_key(): return MLDSA65PrivateKey.load(_crypt.random(32))


def from_mldsa65_seed_bytes(data): return MLDSA65PrivateKey.load(data)


def from_mldsa65_public_bytes(data): return MLDSA65PublicKey.load(data)


def generate_mldsa87_key(): return MLDSA87PrivateKey.load(_crypt.random(32))


def from_mldsa87_seed_bytes(data): return MLDSA87PrivateKey.load(data)


def from_mldsa87_public_bytes(data): return MLDSA87PublicKey.load(data)


class MLDSAMuHasher:
    """The hash of a message to sign, made in parts."""
    __slots__ = ("_c",)

    def __init__(self, public_key, context=None):
        context = _context(context)
        if not isinstance(public_key, _Public):
            raise TypeError("public_key must be an ML-DSA public key.")
        k = _crypt.hash("SHAKE256")
        _crypt.hash_update(k, public_key.public_bytes_raw())
        self._c = _crypt.hash("SHAKE256")
        _crypt.hash_update(self._c, _crypt.hash_end(k, 64) + bytes((0, len(context))) + context)

    def update(self, data):
        data = buf(data)
        if self._c is None:
            raise finalized()
        _crypt.hash_update(self._c, data)

    def copy(self):
        if self._c is None:
            raise finalized()
        r = object.__new__(MLDSAMuHasher)
        r._c = _crypt.hash_copy(self._c)
        return r

    def finalize(self):
        if self._c is None:
            raise finalized()
        c, self._c = self._c, None
        return _crypt.hash_end(c, 64)
