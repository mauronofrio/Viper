import _crypt
from cryptography.hazmat.bindings._rust._args import buf, finalized, number, unsupported

_kinds = None


def _name(algorithm):
    """The name OpenSSL gives to a hash."""
    global _kinds
    if _kinds is None:
        from cryptography.hazmat.primitives import hashes
        _kinds = hashes.HashAlgorithm, hashes.ExtendableOutputFunction
    if not isinstance(algorithm, _kinds[0]):
        raise TypeError("Expected instance of hashes.HashAlgorithm.")
    n = algorithm.name
    k = f"{n}{algorithm.digest_size * 8}" if n in ("blake2b", "blake2s") else n
    if k == "blake2b512" or k == "blake2s256" or _crypt.has_hash(k):
        return k
    raise unsupported(f"{n} is not a supported hash on this backend", "UNSUPPORTED_HASH")


def hash_supported(algorithm):
    try:
        _name(algorithm)
        return True
    except Exception:
        return False


class Hash:
    __slots__ = ("_algorithm", "_c")

    def __init__(self, algorithm, backend=None):
        self._c = _crypt.hash(_name(algorithm))
        self._algorithm = algorithm

    @property
    def algorithm(self): return self._algorithm

    def update(self, data):
        data = buf(data)
        if self._c is None:
            raise finalized()
        _crypt.hash_update(self._c, data)

    def finalize(self):
        c = self._c
        if c is None:
            raise finalized()
        r = _crypt.hash_end(c, self._algorithm.digest_size if isinstance(self._algorithm, _kinds[1]) else None)
        self._c = None
        return r

    def copy(self):
        if self._c is None:
            raise finalized()
        r = object.__new__(Hash)
        r._algorithm, r._c = self._algorithm, _crypt.hash_copy(self._c)
        return r

    @staticmethod
    def hash(algorithm, data):
        h = Hash(algorithm)
        h.update(data)
        return h.finalize()


class XOFHash:
    __slots__ = ("_algorithm", "_c", "_left", "_squeezed")

    def __init__(self, algorithm):
        if not hasattr(_crypt, "hash_squeeze"):
            raise unsupported("Extendable output functions are not supported on this backend.")
        from cryptography.hazmat.primitives.hashes import ExtendableOutputFunction
        if not isinstance(algorithm, ExtendableOutputFunction):
            raise TypeError("Expected instance of an extendable output function.")
        self._c = _crypt.hash(_name(algorithm))
        self._algorithm, self._left, self._squeezed = algorithm, algorithm.digest_size, False

    @property
    def algorithm(self): return self._algorithm

    def update(self, data):
        data = buf(data)
        if self._squeezed:
            from cryptography.exceptions import AlreadyFinalized
            raise AlreadyFinalized("Context was already squeezed.")
        _crypt.hash_update(self._c, data)

    def squeeze(self, length):
        length = number(length, "length")
        self._squeezed = True
        if length > self._left:
            raise ValueError("Exceeded maximum squeeze limit specified by digest_size.")
        self._left -= length
        return _crypt.hash_squeeze(self._c, length)

    def copy(self):
        r = object.__new__(XOFHash)
        r._algorithm, r._left, r._squeezed, r._c = self._algorithm, self._left, self._squeezed, _crypt.hash_copy(self._c)
        return r
