"""The keys that are octets: Ed25519, Ed448, X25519 and X448."""
import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact, openssl_failed
from cryptography.hazmat.bindings._rust._pkey import Private, Public, invalid_signature


class RawPrivate(Private):
    __slots__ = ()
    _is_raw, _other = True, None

    @classmethod
    def generate(cls): return cls.new(_ckeys.raw_generate(cls._kind))

    @classmethod
    def load(cls, data, what):
        h = _ckeys.raw(cls._kind, True, buf(data))
        if h is None:
            raise ValueError(what if what[-1] != " " else what + (", ".join(e[4] for e in _crypt.last()) or "OpenSSL error"))
        return cls.new(h)

    def public_key(self): return self._other.new(_ckeys.raw(self._kind, False, _ckeys.raw_bytes(self._h, False)))

    def private_bytes_raw(self): return _ckeys.raw_bytes(self._h, True)


class RawPublic(Public):
    __slots__ = ()
    _is_raw = True

    @classmethod
    def load(cls, data, what):
        h = _ckeys.raw(cls._kind, False, exact(data, "data"))
        if h is None:
            raise ValueError(what)
        return cls.new(h)

    def public_bytes_raw(self): return _ckeys.raw_bytes(self._h, False)


def sign(k, data): return _ckeys.sign_message(k._h, buf(data), None, False)


def verify(k, signature, data):
    signature = buf(signature, "signature")
    if not _ckeys.verify_message(k._h, signature, buf(data), None, False):
        raise invalid_signature()


def exchange(k, other, kind):
    r = _ckeys.derive(k._h, exact(other, "peer_public_key", kind)._h, True)
    if r is None:
        raise ValueError("Error computing shared key.")
    return r
