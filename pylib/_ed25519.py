"""The names of PyNaCl that paramiko uses, over cryptography. PyNaCl itself is a compiled library."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class CryptoError(Exception):
    __module__ = "nacl.exceptions"


class BadSignatureError(CryptoError):
    __module__ = "nacl.exceptions"


class _Raw:
    __slots__ = ("_raw",)

    def __init__(self, key):
        if not isinstance(key, bytes):
            raise TypeError(self._what + " must be created from " + self._from)
        if len(key) != 32:
            raise ValueError(f"The {self._name} must be exactly 32 bytes long")
        self._raw = key

    def __bytes__(self): return self._raw

    def __eq__(self, other): return type(other) is type(self) and self._raw == other._raw

    def __ne__(self, other): return not self == other

    def __hash__(self): return hash(self._raw)

    def encode(self): return self._raw


class VerifyKey(_Raw):
    __module__ = "nacl.signing"
    __slots__ = ()
    _what, _from, _name = "VerifyKey", "32 bytes", "key"

    def verify(self, message, signature):
        if not isinstance(signature, bytes):
            raise TypeError("Verification signature must be created from 64 bytes")
        if len(signature) != 64:
            raise ValueError("The signature must be exactly 64 bytes long")
        try:
            Ed25519PublicKey.from_public_bytes(self._raw).verify(signature, message)
        except InvalidSignature:
            raise BadSignatureError("Signature was forged or corrupt") from None
        return message


class SignedMessage(bytes):
    __module__ = "nacl.signing"

    @property
    def signature(self): return self[:64]

    @property
    def message(self): return self[64:]


class SigningKey(_Raw):
    __module__ = "nacl.signing"
    __slots__ = ("_key", "verify_key")
    _what, _from, _name = "SigningKey", "a 32 byte seed", "seed"

    def __init__(self, seed):
        super().__init__(seed)
        self._key = Ed25519PrivateKey.from_private_bytes(seed)
        self.verify_key = VerifyKey(self._key.public_key().public_bytes_raw())

    def sign(self, message): return SignedMessage(self._key.sign(message) + message)


class signing:
    SigningKey, VerifyKey = SigningKey, VerifyKey


class exceptions:
    BadSignatureError, CryptoError = BadSignatureError, CryptoError
