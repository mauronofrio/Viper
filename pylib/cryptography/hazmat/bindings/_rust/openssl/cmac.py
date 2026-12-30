import _crypt
from cryptography.hazmat.bindings._rust._args import buf, openssl_failed, unsupported
from cryptography.hazmat.bindings._rust.openssl._mac import Mac


class CMAC(Mac):
    __slots__ = ()

    def __init__(self, algorithm, backend=None):
        from cryptography.hazmat.bindings._rust.openssl.ciphers import _cipher
        from cryptography.hazmat.primitives.ciphers import BlockCipherAlgorithm, modes
        if not isinstance(algorithm, BlockCipherAlgorithm):
            raise TypeError("Expected instance of BlockCipherAlgorithm.")
        n = _cipher(algorithm, modes.CBC)
        if n is None:
            raise unsupported("CMAC is not supported with this algorithm", "UNSUPPORTED_CIPHER")
        self._c = _crypt.mac("CMAC", n, buf(algorithm.key, None))
        if self._c is None:
            openssl_failed([])

    def copy(self): return self._copied(object.__new__(CMAC))
