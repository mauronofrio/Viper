import _ckeys
from cryptography.hazmat.bindings._rust._args import buf, exact, number, unsupported
from cryptography.hazmat.bindings._rust._pkey import Private, Public, big, bits, digested, invalid_signature
from cryptography.hazmat.bindings._rust._pkey import number as _number
from cryptography.hazmat.bindings._rust.openssl._numbers import Numbers, field, ints
from cryptography.hazmat.bindings._rust.openssl.hashes import _name


def _check(h):
    if not _ckeys.rsa_check(h):
        raise ValueError("Invalid private key")


def _check_public(e, n):
    if n < 3:
        raise ValueError("n must be >= 3.")
    if e < 3 or e >= n:
        raise ValueError("e must be >= 3 and < n.")
    if not e & 1:
        raise ValueError("e must be odd.")


def _private(kind, h, curve=None, skip=False):
    if not skip:
        _check(h)
    return RSAPrivateKey.new(h)


def _public(kind, h, curve=None):
    n, e = _ckeys.rsa_parts(h)[:2]
    _check_public(_number(e), _number(n))
    return RSAPublicKey.new(h)


def generate_private_key(public_exponent, key_size):
    e, n = number(public_exponent, "public_exponent", 32), number(key_size, "key_size", 32)
    return RSAPrivateKey.new(_ckeys.rsa_generate(big(e), n))


def _padding(p):
    from cryptography.hazmat.primitives.asymmetric import padding
    if not isinstance(p, padding.AsymmetricPadding):
        raise TypeError("Padding must be an instance of AsymmetricPadding.")
    return padding


def _mask(m, p):
    if not isinstance(p._mgf, m.MGF1):
        raise unsupported("Only MGF1 is supported.", "UNSUPPORTED_MGF")


def _other(p): return unsupported(f"{p.name} is not supported by this backend.", "UNSUPPORTED_PADDING")


_oaep = {"sha1", "sha224", "sha256", "sha384", "sha512"}


def _crypted(op, h, data, p):
    m = _padding(p)
    if isinstance(p, m.PKCS1v15):
        return _ckeys.rsa_do(op, h, data, None, "", None, None, 0, None)
    if not isinstance(p, m.OAEP):
        raise _other(p)
    _mask(m, p)
    mask, md = _name(p._mgf._algorithm), _name(p._algorithm)
    if mask not in _oaep or md not in _oaep:
        raise unsupported("This combination of padding and hash algorithm is not supported", "UNSUPPORTED_PADDING")
    return _ckeys.rsa_do(op, h, data, None, "oaep", md, mask, 0, None if p._label is None else exact(p._label, None))


def _signed(op, h, size, data, signature, p, algorithm):
    m = _padding(p)
    kind, mask, salt = "", None, 0
    if isinstance(p, m.PSS):
        _mask(m, p)
        from cryptography.hazmat.primitives.hashes import HashAlgorithm
        if not isinstance(algorithm, HashAlgorithm):
            raise TypeError("Expected instance of hashes.HashAlgorithm.")
        if algorithm.digest_size + 2 > size:
            raise ValueError("Digest too large for key size. Use a larger key or different digest.")
        kind, salt = "pss", p._salt_length
        if isinstance(salt, m._DigestLength):
            salt = -1
        elif isinstance(salt, m._Auto) and op == "sign":
            raise ValueError("PSS salt length can only be set to Auto when verifying")
        elif isinstance(salt, (m._MaxLength, m._Auto)):
            salt = -2
        else:
            salt = number(salt, None, 32, True)
    elif not isinstance(p, m.PKCS1v15):
        raise _other(p)
    md = None if algorithm is None else _name(algorithm)
    if kind:
        mask = _name(p._mgf._algorithm)
    r = _ckeys.rsa_do(op, h, data, signature, kind, md, mask, salt, None)
    if r == "init":
        raise ValueError("Unable to sign/verify with this key")
    if r == "digest":
        raise unsupported(f"{algorithm.name} is not supported by this backend for RSA signing.", "UNSUPPORTED_HASH")
    if r == "padding":
        raise unsupported(f"{p.name} is not supported for the RSA signature operation", "UNSUPPORTED_PADDING")
    return r


def _to_sign(data, algorithm):
    from cryptography.hazmat.primitives.asymmetric.utils import NoDigestInfo
    return (data, None) if isinstance(algorithm, NoDigestInfo) else digested(data, algorithm)


class RSAPrivateKey(Private):
    __slots__ = ()
    _kind = "RSA"

    def sign(self, data, padding, algorithm):
        data, algorithm = _to_sign(buf(data), algorithm)
        r = _signed("sign", self._h, (self.key_size + 7) // 8, data, None, padding, algorithm)
        if r is None:
            raise ValueError("Digest or salt length too long for key size. Use a larger key or shorter salt length if you are specifying a PSS salt")
        return r

    def decrypt(self, ciphertext, padding):
        if len(exact(ciphertext, "ciphertext")) != (self.key_size + 7) // 8:
            raise ValueError("Ciphertext length must be equal to key size.")
        r = _crypted("decrypt", self._h, ciphertext, padding)
        if r is None:
            raise ValueError("Decryption failed")
        return r

    @property
    def key_size(self): return bits(_ckeys.rsa_parts(self._h)[0])

    def public_key(self):
        n, e = _ckeys.rsa_parts(self._h)[:2]
        return RSAPublicKey.new(_ckeys.rsa(n, e, None))

    def private_numbers(self):
        n, e, d, p, q, dmp1, dmq1, iqmp = map(_number, _ckeys.rsa_parts(self._h))
        return RSAPrivateNumbers(p, q, d, dmp1, dmq1, iqmp, RSAPublicNumbers(e, n))


class RSAPublicKey(Public):
    __slots__ = ()
    _kind = "RSA"

    def verify(self, signature, data, padding, algorithm):
        signature = buf(signature, "signature")
        data, algorithm = _to_sign(buf(data), algorithm)
        if _signed("verify", self._h, (self.key_size + 7) // 8, data, signature, padding, algorithm) is None:
            raise invalid_signature()

    def encrypt(self, plaintext, padding):
        r = _crypted("encrypt", self._h, exact(plaintext, "plaintext"), padding)
        if r is None:
            raise ValueError("Encryption failed")
        return r

    def recover_data_from_signature(self, signature, padding, algorithm):
        from cryptography.hazmat.primitives.asymmetric.utils import NoDigestInfo, Prehashed
        exact(signature, "signature")
        if isinstance(algorithm, NoDigestInfo):
            algorithm = None
        if isinstance(algorithm, Prehashed):
            raise TypeError("Prehashed is only supported in the sign and verify methods. It cannot be used with recover_data_from_signature.")
        r = _signed("recover", self._h, (self.key_size + 7) // 8, signature, None, padding, algorithm)
        if r is None:
            raise invalid_signature()
        return r

    @property
    def key_size(self): return bits(_ckeys.rsa_parts(self._h)[0])

    def public_numbers(self):
        n, e = _ckeys.rsa_parts(self._h)[:2]
        return RSAPublicNumbers(_number(e), _number(n))


class RSAPrivateNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.rsa"
    __slots__ = ()

    def __init__(self, p, q, d, dmp1, dmq1, iqmp, public_numbers): self._v = *ints(p=p, q=q, d=d, dmp1=dmp1, dmq1=dmq1, iqmp=iqmp), exact(public_numbers, "public_numbers", RSAPublicNumbers)

    p, q, d, dmp1, dmq1, iqmp, public_numbers = map(field, range(7))

    def private_key(self, backend=None, *, unsafe_skip_rsa_key_validation=False):
        p, q, d, dmp1, dmq1, iqmp, public = self._v
        e, n = public._v
        if n < 3:
            raise ValueError("modulus must be >= 3.")
        for name, x in (("p", p), ("q", q), ("dmp1", dmp1), ("dmq1", dmq1), ("iqmp", iqmp), ("private_exponent", d)):
            if x >= n:
                raise ValueError(f"{name} must be < modulus.")
        if e < 3 or e >= n:
            raise ValueError("public_exponent must be >= 3 and < modulus.")
        for name, x in (("public_exponent", e), ("dmp1", dmp1), ("dmq1", dmq1)):
            if not x & 1:
                raise ValueError(f"{name} must be odd.")
        if p * q != n:
            raise ValueError("p*q must equal modulus.")
        h = _ckeys.rsa(*map(big, (n, e, d, p, q, dmp1, dmq1, iqmp)))
        if not unsafe_skip_rsa_key_validation:
            _check(h)
        return RSAPrivateKey.new(h)

    def __hash__(self): return hash(self._v)


class RSAPublicNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.rsa"
    __slots__ = ()

    def __init__(self, e, n): self._v = ints(e=e, n=n)

    e, n = field(0), field(1)

    def public_key(self, backend=None):
        n, e = big(self.n), big(self.e)
        _check_public(self.e, self.n)
        return RSAPublicKey.new(_ckeys.rsa(n, e, None))

    def __hash__(self): return hash(self._v)

    def __repr__(self): return f"<RSAPublicNumbers(e={self.e}, n={self.n})>"
