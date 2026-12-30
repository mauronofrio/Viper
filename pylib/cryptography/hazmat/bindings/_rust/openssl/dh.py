import warnings

import _ckeys
from cryptography.hazmat.bindings._rust import _der, _pem, _pkey
from cryptography.hazmat.bindings._rust._args import exact, number
from cryptography.hazmat.bindings._rust._pkey import Key, Private, Public, big, bits, uint
from cryptography.hazmat.bindings._rust._pkey import number as _number
from cryptography.hazmat.bindings._rust._serial import Encoding, ParameterFormat, PrivateFormat, PublicFormat
from cryptography.hazmat.bindings._rust.openssl._numbers import Numbers, field, ints


def _warn():
    from cryptography.utils import DeprecatedIn50
    warnings.warn("Diffie-Hellman over finite fields (FFDH) is deprecated and support will be removed in a future release. Use a more modern key exchange algorithm.", DeprecatedIn50, stacklevel=5)


def _check(h):
    if bits(_ckeys.dh_parts(h)[0]) < 512 or not _ckeys.dh_check(h):
        raise ValueError("Invalid DH parameters")
    return h


def _private(kind, h, curve=None, skip=False):
    _check(h)
    _warn()
    return DHPrivateKey.new(h)


def _public(kind, h, curve=None):
    _check(h)
    _warn()
    return DHPublicKey.new(h)


def generate_parameters(generator, key_size, backend=None):
    generator, key_size = number(generator, "generator", 32), number(key_size, "key_size", 32)
    if key_size < 512:
        raise ValueError("DH key_size must be at least 512 bits")
    if generator != 2 and generator != 5:
        raise ValueError("DH generator must be 2 or 5")
    h = _ckeys.dh_parameters(generator, key_size)
    if h is None:
        raise ValueError("Unable to generate DH parameters")
    return DHParameters.new(h)


def _load(data, x942):
    r = _der.load(_pkey.DH_X942 if x942 else _pkey.DH_BASIC, data)
    return DHParameters.new(_check(_ckeys.dh(r.p, r.q if x942 else None, r.g, None, None)))


def from_der_parameters(data, backend=None): return _load(exact(data, "data"), True)


def from_pem_parameters(data, backend=None):
    p = _pem.find(exact(data, "data"), ("DH PARAMETERS", "X9.42 DH PARAMETERS"), "Valid PEM but no BEGIN DH PARAMETERS/END DH PARAMETERS delimiters. Are you sure this is a DH parameters?")
    return _load(p.data, p.tag == "X9.42 DH PARAMETERS")


def _optional(b): return None if b is None else _number(b)


def _parameter_numbers(h):
    p, q, g = _ckeys.dh_parts(h)[:3]
    return DHParameterNumbers(_number(p), _number(g), _optional(q))


class _Common:
    __slots__ = ()

    @property
    def key_size(self): return bits(_ckeys.dh_parts(self._h)[0])

    def parameters(self): return DHParameters.new(_ckeys.dh(*_ckeys.dh_parts(self._h)[:3], None, None))


class DHPrivateKey(_Common, Private):
    __slots__ = ()
    _kind = "DH"

    def exchange(self, peer_public_key):
        exact(peer_public_key, "peer_public_key", DHPublicKey)
        r = _ckeys.derive(self._h, peer_public_key._h, True)
        if r is None:
            raise ValueError("Error computing shared key.")
        return r

    def private_numbers(self):
        y, x = map(_number, _ckeys.dh_parts(self._h)[3:])
        return DHPrivateNumbers(x, DHPublicNumbers(y, _parameter_numbers(self._h)))

    def public_key(self): return DHPublicKey.new(_ckeys.dh(*_ckeys.dh_parts(self._h)[:4], None))

    def private_bytes(self, encoding, format, encryption_algorithm):
        exact(encoding, "encoding", Encoding)
        if exact(format, "format", PrivateFormat) is not PrivateFormat.PKCS8:
            raise ValueError("DH private keys support only PKCS8 serialization")
        return super().private_bytes(encoding, format, encryption_algorithm)


class DHPublicKey(_Common, Public):
    __slots__ = ()
    _kind = "DH"

    def public_bytes(self, encoding, format):
        exact(encoding, "encoding", Encoding)
        if exact(format, "format", PublicFormat) is not PublicFormat.SubjectPublicKeyInfo:
            raise ValueError("DH public keys support only SubjectPublicKeyInfo serialization")
        return super().public_bytes(encoding, format)

    def public_numbers(self): return DHPublicNumbers(_number(_ckeys.dh_parts(self._h)[3]), _parameter_numbers(self._h))


class DHParameters(Key):
    __slots__ = ()

    def generate_private_key(self): return DHPrivateKey.new(_ckeys.dh_generate(self._h))

    def parameter_numbers(self): return _parameter_numbers(self._h)

    def parameter_bytes(self, encoding, format):
        exact(encoding, "encoding", Encoding)
        exact(format, "format", ParameterFormat)
        p, q, g = _ckeys.dh_parts(self._h)[:3]
        der = _pkey.DH_X942.dump(_der.Record(p=uint(p), g=uint(g), q=None if q is None else uint(q)))
        return _pem.encoded("DH PARAMETERS" if q is None else "X9.42 DH PARAMETERS", der, encoding)


class DHPrivateNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dh"
    __slots__ = ()

    def __init__(self, x, public_numbers): self._v = *ints(x=x), exact(public_numbers, "public_numbers", DHPublicNumbers)

    x, public_numbers = field(0), field(1)

    def private_key(self, backend=None):
        y, params = self.public_numbers._v
        parts = params._checked()
        return DHPrivateKey.new(_ckeys.dh(*parts, big(y), big(self.x)))


class DHPublicNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dh"
    __slots__ = ()

    def __init__(self, y, parameter_numbers): self._v = *ints(y=y), exact(parameter_numbers, "parameter_numbers", DHParameterNumbers)

    y, parameter_numbers = field(0), field(1)

    def public_key(self, backend=None): return DHPublicKey.new(_ckeys.dh(*self.parameter_numbers._checked(), big(self.y), None))


class DHParameterNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.dh"
    __slots__ = ()

    def __init__(self, p, g, q=None):
        self._v = *ints(p=p, g=g), exact(q, "q", int, True)
        if g < 2:
            raise ValueError("DH generator must be 2 or greater")
        if p.bit_length() < 512:
            raise ValueError("p (modulus) must be at least 512-bit")

    p, g, q = map(field, range(3))

    def _parts(self): return big(self.p), None if self.q is None else big(self.q), big(self.g)

    def _checked(self):
        parts = self._parts()
        _check(_ckeys.dh(*parts, None, None))
        return parts

    def parameters(self, backend=None): return DHParameters.new(_ckeys.dh(*self._checked(), None, None))
