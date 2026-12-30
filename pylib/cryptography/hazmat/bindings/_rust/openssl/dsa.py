import warnings

import _ckeys
from cryptography.hazmat.bindings._rust._args import OpenSSLError, buf, exact, number
from cryptography.hazmat.bindings._rust._pkey import Key, Private, Public, big, bits, digested, invalid_signature
from cryptography.hazmat.bindings._rust._pkey import number as _number
from cryptography.hazmat.bindings._rust.openssl._numbers import Numbers, field, ints


def _warn():
    from cryptography.utils import DeprecatedIn51
    warnings.warn("DSA is deprecated and support will be removed in a future release. Use a more modern signature algorithm.", DeprecatedIn51, stacklevel=5)


def _private(kind, h, curve=None, skip=False):
    _warn()
    return DSAPrivateKey.new(h)


def _public(kind, h, curve=None):
    _warn()
    return DSAPublicKey.new(h)


def generate_parameters(key_size): return DSAParameters.new(_ckeys.dsa_parameters(number(key_size, "key_size", 32)))


class _Common:
    __slots__ = ()

    @property
    def key_size(self): return bits(_ckeys.dsa_parts(self._h)[0])

    def parameters(self): return DSAParameters.new(_ckeys.dsa(*_ckeys.dsa_parts(self._h)[:3], None, None))


def _public_numbers(h):
    p, q, g, y = map(_number, _ckeys.dsa_parts(h)[:4])
    return DSAPublicNumbers(y, DSAParameterNumbers(p, q, g))


class DSAPrivateKey(_Common, Private):
    __slots__ = ()
    _kind = "DSA"

    def sign(self, data, algorithm):
        r = _ckeys.sign(self._h, digested(buf(data), algorithm)[0], False, None)
        if type(r) is not bytes:
            raise ValueError("DSA signing failed. This generally indicates an invalid key.", [OpenSSLError(e) for e in r])
        return r

    def public_key(self): return DSAPublicKey.new(_ckeys.dsa(*_ckeys.dsa_parts(self._h)[:4], None))

    def private_numbers(self): return DSAPrivateNumbers(_number(_ckeys.dsa_parts(self._h)[4]), _public_numbers(self._h))


class DSAPublicKey(_Common, Public):
    __slots__ = ()
    _kind = "DSA"

    def verify(self, signature, data, algorithm):
        signature = buf(signature, "signature")
        if not _ckeys.verify(self._h, signature, digested(buf(data), algorithm)[0]):
            raise invalid_signature()

    def public_numbers(self): return _public_numbers(self._h)


class DSAParameters(Key):
    __slots__ = ()

    def generate_private_key(self): return DSAPrivateKey.new(_ckeys.dsa_generate(self._h))

    def parameter_numbers(self): return DSAParameterNumbers(*map(_number, _ckeys.dsa_parts(self._h)[:3]))


class DSAPrivateNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dsa"
    __slots__ = ()

    def __init__(self, x, public_numbers): self._v = *ints(x=x), exact(public_numbers, "public_numbers", DSAPublicNumbers)

    x, public_numbers = field(0), field(1)

    def private_key(self, backend=None):
        y, params = self.public_numbers._v
        params._check()
        p, q, g = params._v
        if not 0 < self.x < q:
            raise ValueError("x must be > 0 and < q.")
        if y != pow(g, self.x, p):
            raise ValueError("y must be equal to (g ** x % p).")
        return DSAPrivateKey.new(_ckeys.dsa(big(p), big(q), big(g), big(y), big(self.x)))


class DSAPublicNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dsa"
    __slots__ = ()

    def __init__(self, y, parameter_numbers): self._v = *ints(y=y), exact(parameter_numbers, "parameter_numbers", DSAParameterNumbers)

    y, parameter_numbers = field(0), field(1)

    def public_key(self, backend=None):
        self.parameter_numbers._check()
        return DSAPublicKey.new(_ckeys.dsa(*map(big, (*self.parameter_numbers._v, self.y)), None))

    def __repr__(self): return f"<DSAPublicNumbers(y={self.y}, parameter_numbers={self.parameter_numbers!r})>"


class DSAParameterNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dsa"
    __slots__ = ()

    def __init__(self, p, q, g): self._v = ints(p=p, q=q, g=g)

    p, q, g = map(field, range(3))

    def _check(self):
        if self.p.bit_length() not in (1024, 2048, 3072, 4096):
            raise ValueError("p must be exactly 1024, 2048, 3072, or 4096 bits long")
        if self.q.bit_length() not in (160, 224, 256):
            raise ValueError("q must be exactly 160, 224, or 256 bits long")
        if not 1 < self.g < self.p:
            raise ValueError("g, p don't satisfy 1 < g < p.")

    def parameters(self, backend=None):
        self._check()
        return DSAParameters.new(_ckeys.dsa(*map(big, self._v), None, None))

    def __repr__(self): return f"<DSAParameterNumbers(p={self.p}, q={self.q}, g={self.g})>"
