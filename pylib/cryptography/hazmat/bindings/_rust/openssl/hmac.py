import _crypt
from cryptography.hazmat.bindings._rust._args import buf, unsupported
from cryptography.hazmat.bindings._rust.openssl._mac import Mac
from cryptography.hazmat.bindings._rust.openssl.hashes import _name


class HMAC(Mac):
    __slots__ = ("_algorithm",)

    def __init__(self, key, algorithm, backend=None):
        key = buf(key, "key")
        self._c = _crypt.mac("HMAC", _name(algorithm), key)
        if self._c is None:
            raise unsupported("Digest is not supported for HMAC", "UNSUPPORTED_HASH")
        self._algorithm = algorithm

    @property
    def algorithm(self): return self._algorithm

    def copy(self):
        r = object.__new__(HMAC)
        r._algorithm = self._algorithm
        return self._copied(r)
