import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact, openssl_failed, unsupported
from cryptography.hazmat.bindings._rust._pkey import Private, Public, _no_curve, big, digested, invalid_signature, number
from cryptography.hazmat.bindings._rust.openssl._numbers import Numbers, field, ints

_names = {"secp192r1": "prime192v1", "secp256r1": "prime256v1", **{n: n for n in ("secp224r1", "secp384r1", "secp521r1", "secp256k1", "brainpoolP224r1", "brainpoolP256r1", "brainpoolP320r1", "brainpoolP384r1", "brainpoolP512r1")}}
_infinity = b"\0"


def _curve(c):
    """The name OpenSSL gives to a curve."""
    from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurve
    if not isinstance(c, EllipticCurve):
        raise TypeError("curve must be an EllipticCurve instance")
    n = _names.get(exact(c.name, None, str))
    if n is None or _ckeys.ec_curve(n) is None:
        raise _no_curve(c.name)
    return n


def _known(name):
    from cryptography.hazmat.primitives.asymmetric.ec import _CURVE_TYPES
    return _CURVE_TYPES[name]


def _make(cls, h, name, curve):
    k = cls.new(h)
    k._name, k._curve = name, curve
    return k


def _public_key(h, name, curve):
    if _ckeys.ec_parts(h, False)[0] == _infinity:
        raise ValueError("Cannot load an EC public key where the point is at infinity")
    return _make(ECPublicKey, h, name, curve)


def _private(kind, h, name, skip=False):
    _public_key(h, name, None)
    return _make(ECPrivateKey, h, name, _known(name))


def _public(kind, h, name): return _public_key(h, name, _known(name))


def curve_supported(curve):
    try:
        _curve(curve)
        return True
    except Exception:
        return False


def generate_private_key(curve, backend=None):
    n = _curve(curve)
    return _make(ECPrivateKey, _ckeys.ec_generate(n), n, _known(n))


def derive_private_key(private_value, curve):
    n = _curve(curve) if isinstance(exact(private_value, "py_private_value", int), int) else None
    x = big(private_value)
    p = _ckeys.ec_multiply(n, x)
    if p is None:
        _crypt.fail()
    h = _ckeys.ec(n, p, x)
    if h == "check":
        raise ValueError("Invalid EC key (key out of range, infinity, etc.)")
    if isinstance(h, str):
        raise ValueError("Invalid EC key")
    return _make(ECPrivateKey, h, n, curve)


def from_public_bytes(curve, data):
    exact(data, "data")
    n = _curve(curve)
    p = _ckeys.ec_point(n, data)
    if p is None:
        raise ValueError("Invalid EC key.")
    return _public_key(_ckeys.ec(n, p, None), n, curve)


def _ecdsa(a):
    from cryptography.hazmat.primitives.asymmetric.ec import ECDSA
    if not isinstance(a, ECDSA):
        raise unsupported("Unsupported elliptic curve signature algorithm", "UNSUPPORTED_PUBLIC_KEY_ALGORITHM")


def _coordinates(h):
    p = _ckeys.ec_parts(h, False)[0]
    k = len(p) // 2 + 1
    return number(p[1:k]), number(p[k:])


class ECPrivateKey(Private):
    __slots__ = ("_name", "_curve")
    _kind = "EC"

    @property
    def curve(self): return self._curve

    @property
    def key_size(self): return self._curve.key_size

    def exchange(self, algorithm, peer_public_key):
        from cryptography.hazmat.primitives.asymmetric.ec import ECDH
        exact(peer_public_key, "peer_public_key", ECPublicKey)
        if not isinstance(algorithm, ECDH):
            raise unsupported("Unsupported EC exchange algorithm", "UNSUPPORTED_EXCHANGE_ALGORITHM")
        r = _ckeys.derive(self._h, peer_public_key._h, False)
        if r is None:
            raise ValueError("Error computing shared key.")
        return r

    def sign(self, data, signature_algorithm):
        data = buf(data)
        _ecdsa(signature_algorithm)
        data, a = digested(data, signature_algorithm.algorithm)
        r = _ckeys.sign(self._h, data, True, a.name if signature_algorithm.deterministic_signing else None)
        return r if type(r) is bytes else openssl_failed(r)

    def public_key(self): return _make(ECPublicKey, _ckeys.ec(self._name, _ckeys.ec_parts(self._h, False)[0], None), self._name, self._curve)

    def private_numbers(self): return EllipticCurvePrivateNumbers(number(_ckeys.ec_parts(self._h, False)[1]), EllipticCurvePublicNumbers(*_coordinates(self._h), self._curve))


class ECPublicKey(Public):
    __slots__ = ("_name", "_curve")
    _kind = "EC"

    @property
    def curve(self): return self._curve

    @property
    def key_size(self): return self._curve.key_size

    def verify(self, signature, data, signature_algorithm):
        signature, data = buf(signature, "signature"), buf(data)
        _ecdsa(signature_algorithm)
        if not _ckeys.verify(self._h, signature, digested(data, signature_algorithm.algorithm)[0]):
            raise invalid_signature()

    def public_numbers(self): return EllipticCurvePublicNumbers(*_coordinates(self._h), self._curve)


class EllipticCurvePrivateNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.ec"
    __slots__ = ()

    def __init__(self, private_value, public_numbers): self._v = *ints(private_value=private_value), exact(public_numbers, "public_numbers", EllipticCurvePublicNumbers)

    private_value, public_numbers = field(0), field(1)

    def private_key(self, backend=None):
        n, p = self.public_numbers._point()
        x = big(self.private_value)
        want = _ckeys.ec_multiply(n, x)
        if want is None:
            _crypt.fail()
        h = _ckeys.ec(n, p, x) if want == p else ""
        if isinstance(h, str):
            raise ValueError("Invalid EC key.")
        return _make(ECPrivateKey, h, n, self.public_numbers.curve)

    def __hash__(self): return hash(self._v)


class EllipticCurvePublicNumbers(Numbers):
    __module__ = "cryptography.hazmat.primitives.asymmetric.ec"
    __slots__ = ()

    def __init__(self, x, y, curve):
        from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurve
        self._v = *ints(x=x, y=y), curve
        if not isinstance(curve, EllipticCurve):
            raise TypeError("curve must provide the EllipticCurve interface.")

    x, y, curve = map(field, range(3))

    def _point(self):
        n = _curve(self.curve)
        if self.x < 0 or self.y < 0:
            raise ValueError("Invalid EC key. Both x and y must be non-negative.")
        p = _ckeys.ec_at(n, big(self.x), big(self.y))
        if p is None:
            raise ValueError("Invalid EC key. Point is not on the curve specified.")
        return n, p

    def public_key(self, backend=None):
        n, p = self._point()
        return _public_key(_ckeys.ec(n, p, None), n, self.curve)

    def _key(self): return self.x, self.y, self.curve.name, self.curve.key_size

    def __eq__(self, other): return self._key() == other._key() if type(other) is type(self) else NotImplemented

    def __hash__(self): return hash(self._key())

    def __repr__(self): return f"<EllipticCurvePublicNumbers(curve={self.curve.name}, x={self.x}, y={self.y})>"
