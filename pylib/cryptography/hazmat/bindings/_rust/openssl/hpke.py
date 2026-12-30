"""Hybrid public key encryption (RFC 9180)."""
from cryptography.hazmat.bindings._rust._args import Enum, buf, enum, exact
from cryptography.hazmat.bindings._rust._serial import Encoding, PublicFormat
from cryptography.hazmat.bindings._rust.openssl import ec, x25519
from cryptography.hazmat.bindings._rust.openssl.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.bindings._rust.openssl.hashes import Hash
from cryptography.hazmat.bindings._rust.openssl.kdf import HKDFExpand, _extract


class KEM(Enum):
    __slots__ = ()

    def enc_length(self): return _kems[self._name][2]


class KDF(Enum):
    __slots__ = ()


class AEAD(Enum):
    __slots__ = ()


enum(KEM, "X25519 P256 P384 P521 MLKEM768 MLKEM1024 MLKEM768_X25519 MLKEM1024_P384")
enum(KDF, "HKDF_SHA256 HKDF_SHA384 HKDF_SHA512 SHAKE128 SHAKE256")
enum(AEAD, "AES_128_GCM AES_256_GCM CHACHA20_POLY1305")
# Number, sizes of the secret and of what is sent, curve, hash
_kems = {"X25519": (0x20, 32, 32, None, "SHA256"), "P256": (0x10, 32, 65, "SECP256R1", "SHA256"), "P384": (0x11, 48, 97, "SECP384R1", "SHA384"), "P521": (0x12, 64, 133, "SECP521R1", "SHA512"), "MLKEM768": (0x41, 32, 1088, None, None),
         "MLKEM1024": (0x42, 32, 1568, None, None), "MLKEM768_X25519": (0x647a, 32, 1120, None, None), "MLKEM1024_P384": (0x51, 32, 1665, None, None)}
_kdfs = {"HKDF_SHA256": (1, "SHA256", 0), "HKDF_SHA384": (2, "SHA384", 0), "HKDF_SHA512": (3, "SHA512", 0), "SHAKE128": (0x10, "SHAKE128", 32), "SHAKE256": (0x11, "SHAKE256", 64)}
_aeads = {"AES_128_GCM": (1, 16, AESGCM), "AES_256_GCM": (2, 32, AESGCM), "CHACHA20_POLY1305": (3, 32, ChaCha20Poly1305)}


def _u16(n): return n.to_bytes(2, "big")


def _hash(name, *args):
    from cryptography.hazmat.primitives import hashes
    return getattr(hashes, name)(*args)


def _labeled_extract(h, suite, salt, label, data): return _extract(_hash(h), salt, b"HPKE-v1" + suite + label + data)


def _labeled_expand(h, suite, key, label, info, size): return HKDFExpand(_hash(h), size, _u16(size) + b"HPKE-v1" + suite + label + info).derive(key)


def _is_ec(key, side, curve, name):
    from cryptography.hazmat.primitives.asymmetric import ec as e
    if not isinstance(key, getattr(e, f"EllipticCurve{side}Key")):
        raise TypeError(f"Expected EllipticCurve{side}Key for {name}")
    if not isinstance(key.curve, getattr(e, curve)):
        raise TypeError(f"Expected EllipticCurve{side}Key on {curve.lower()} for {name}")


def _is(key, kind, side, name):
    """Checks a key that is of no curve."""
    if kind == "X25519":
        from cryptography.hazmat.primitives.asymmetric import x25519 as m
    else:
        from cryptography.hazmat.primitives.asymmetric import mlkem as m
    if not isinstance(key, getattr(m, f"{kind}{side}Key")):
        raise TypeError(f"Expected {kind}{side}Key for {name}")


def _point(key): return key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)


def _make(curve):
    from cryptography.hazmat.primitives.asymmetric import ec as e
    return x25519.generate_key() if curve is None else ec.generate_private_key(getattr(e, curve)())


def _read(curve, data):
    from cryptography.hazmat.primitives.asymmetric import ec as e
    return x25519.from_public_bytes(data) if curve is None else ec.from_public_bytes(getattr(e, curve)(), data)


def _write(curve, key): return key.public_bytes_raw() if curve is None else _point(key)


def _exchange(curve, key, other):
    from cryptography.hazmat.primitives.asymmetric import ec as e
    return key.exchange(other) if curve is None else key.exchange(e.ECDH(), other)


class _HybridPrivate:
    __slots__ = ("_pq", "_t")

    def __init__(self, mlkem_key, t):
        _is(mlkem_key, self._kind, "Private", "mlkem_key")
        self._check(t, "Private")
        self._pq, self._t = mlkem_key, t

    def public_key(self):
        r = object.__new__(self._other)
        r._pq, r._t = self._pq.public_key(), self._t.public_key()
        return r

    def _decapsulate(self, enc):
        a, b = enc[:self._cut], enc[self._cut:]
        s = self._pq.decapsulate(a)
        return self._combine(s, _exchange(self._curve, self._t, _read(self._curve, b)), b, self._t.public_key())


class _HybridPublic:
    __slots__ = ("_pq", "_t")

    def __init__(self, mlkem_key, t):
        _is(mlkem_key, self._kind, "Public", "mlkem_key")
        self._check(t, "Public")
        self._pq, self._t = mlkem_key, t

    def _encapsulate(self):
        s, a = self._pq.encapsulate()
        k = _make(self._curve)
        b = _write(self._curve, k.public_key())
        return self._combine(s, _exchange(self._curve, k, self._t), b, self._t), a + b


class _X25519:
    __slots__ = ()
    _kind, _curve, _cut, _label = "MLKEM768", None, 1088, b"\\.//^\\"

    def _check(self, key, side): _is(key, "X25519", side, "x25519_key")

    def _combine(self, a, b, sent, key): return _digest(_hash("SHA3_256"), a, b, sent, _write(self._curve, key), self._label)


class _P384(_X25519):
    __slots__ = ()
    _kind, _curve, _cut, _label = "MLKEM1024", "SECP384R1", 1568, b"MLKEM1024-P384"

    def _check(self, key, side): _is_ec(key, side, self._curve, "p384_key")


def _digest(h, *parts):
    h = Hash(h)
    for x in parts:
        h.update(x)
    return h.finalize()


class MLKEM768X25519PublicKey(_X25519, _HybridPublic):
    __slots__ = ()

    def __init__(self, mlkem_key, x25519_key): super().__init__(mlkem_key, x25519_key)


class MLKEM768X25519PrivateKey(_X25519, _HybridPrivate):
    __slots__ = ()
    _other = MLKEM768X25519PublicKey

    def __init__(self, mlkem_key, x25519_key): super().__init__(mlkem_key, x25519_key)


class MLKEM1024P384PublicKey(_P384, _HybridPublic):
    __slots__ = ()

    def __init__(self, mlkem_key, p384_key): super().__init__(mlkem_key, p384_key)


class MLKEM1024P384PrivateKey(_P384, _HybridPrivate):
    __slots__ = ()
    _other = MLKEM1024P384PublicKey

    def __init__(self, mlkem_key, p384_key): super().__init__(mlkem_key, p384_key)


_hybrids = {"MLKEM768_X25519": (MLKEM768X25519PrivateKey, MLKEM768X25519PublicKey), "MLKEM1024_P384": (MLKEM1024P384PrivateKey, MLKEM1024P384PublicKey)}


class Suite:
    __slots__ = ("_kem", "_kdf", "_aead", "_ids")

    def __init__(self, kem, kdf, aead):
        self._kem, self._kdf, self._aead = exact(kem, "kem", KEM)._name, exact(kdf, "kdf", KDF)._name, exact(aead, "aead", AEAD)._name
        k = _u16(_kems[self._kem][0])
        self._ids = b"KEM" + k, b"HPKE" + k + _u16(_kdfs[self._kdf][0]) + _u16(_aeads[self._aead][0])

    def _check(self, key, side):
        n = self._kem
        curve, name = _kems[n][3], "KEM." + n
        if curve is not None:
            _is_ec(key, side, curve, name)
        elif n not in _hybrids:
            _is(key, n, side, name)
        elif not isinstance(key, _hybrids[n][side == "Public"]):
            raise TypeError(f"Expected {n.replace('_', '')}{side}Key for {name}")

    def _shared(self, secret, sent, key):
        _, size, _, curve, h = _kems[self._kem]
        return _labeled_expand(h, self._ids[0], _labeled_extract(h, self._ids[0], None, b"eae_prk", secret), b"shared_secret", sent + _write(curve, key), size)

    def _encap(self, key):
        """The secret and what is sent for it."""
        if self._kem in _hybrids:
            return key._encapsulate()
        curve, h = _kems[self._kem][3:]
        if h is None:
            return key.encapsulate()
        k = _make(curve)
        sent = _write(curve, k.public_key())
        return self._shared(_exchange(curve, k, key), sent, key), sent

    def _decap(self, sent, key):
        if self._kem in _hybrids:
            return key._decapsulate(sent)
        curve, h = _kems[self._kem][3:]
        if h is None:
            return key.decapsulate(sent)
        return self._shared(_exchange(curve, key, _read(curve, sent)), sent, key.public_key())

    def _keys(self, secret, info):
        """The cipher with its key, and the nonce."""
        _, h, out = _kdfs[self._kdf]
        _, size, cipher = _aeads[self._aead]
        ids = self._ids[1]
        if out:
            if len(info) > 65535:
                raise ValueError("info is too large.")
            n = size + 12 + out
            k = _digest(_hash(h, n), b"\0\0" + _u16(len(secret)) + secret, b"HPKE-v1", ids, _u16(6), b"secret", _u16(n), b"\0\0\0" + _u16(len(info)) + info)
            return cipher(k[:size]), k[size:size + 12]
        context = b"\0" + _labeled_extract(h, ids, None, b"psk_id_hash", b"") + _labeled_extract(h, ids, None, b"info_hash", info)
        k = _labeled_extract(h, ids, secret, b"secret", b"")
        return cipher(_labeled_expand(h, ids, k, b"key", context, size)), _labeled_expand(h, ids, k, b"base_nonce", context, 12)

    def _encrypt(self, plaintext, public_key, info, aad):
        plaintext, info = buf(plaintext, "plaintext"), b"" if info is None else buf(info, "info")
        self._check(public_key, "Public")
        secret, sent = self._encap(public_key)
        cipher, nonce = self._keys(secret, info)
        return sent + cipher.encrypt(nonce, plaintext, aad)

    def _decrypt(self, ciphertext, private_key, info, aad):
        from cryptography.exceptions import InvalidTag
        ciphertext, info = buf(ciphertext, "ciphertext"), b"" if info is None else buf(info, "info")
        self._check(private_key, "Private")
        n = _kems[self._kem][2]
        if len(ciphertext) < n + 16:
            raise InvalidTag
        try:
            secret = self._decap(ciphertext[:n], private_key)
        except Exception:
            raise InvalidTag from None
        cipher, nonce = self._keys(secret, info)
        return cipher.decrypt(nonce, ciphertext[n:], aad)

    def encrypt(self, plaintext, public_key, info=None): return self._encrypt(plaintext, public_key, info, None)

    def decrypt(self, ciphertext, private_key, info=None): return self._decrypt(ciphertext, private_key, info, None)


def _encrypt_with_aad(suite, plaintext, public_key, info=None, aad=None): return suite._encrypt(plaintext, public_key, info, aad)


def _decrypt_with_aad(suite, ciphertext, private_key, info=None, aad=None): return suite._decrypt(ciphertext, private_key, info, aad)
