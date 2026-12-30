"""The half of cryptography that is written in Rust, over the same OpenSSL (see runtime/ext_crypt.cpp)."""
from cryptography.hazmat.bindings._rust import _oids
from cryptography.hazmat.bindings._rust._args import exact
from cryptography.hazmat.bindings._rust._padding import ANSIX923PaddingContext, ANSIX923UnpaddingContext, PKCS7PaddingContext, PKCS7UnpaddingContext
from cryptography.hazmat.bindings._rust._serial import Encoding, ParameterFormat, PrivateFormat, PublicFormat


def _valid(s):
    """An object identifier in its normal form, or None."""
    p = s.split(".")
    if len(p) < 2 or not all(x.isascii() and x.isdigit() for x in p):
        return None
    n = [int(x) for x in p]
    if n[0] > 2 or n[0] < 2 and n[1] > 39 or max(n) >> 128:
        return None
    if sum(max(-(-x.bit_length() // 7), 1) for x in [n[0] * 40 + n[1], *n[2:]]) > 63:
        return None
    return ".".join(map(str, n))


class ObjectIdentifier:
    __slots__ = ("_s",)

    def __init__(self, value):
        self._s = _valid(exact(value, "value", str))
        if self._s is None:
            raise ValueError("error parsing asn1 value: ParseError { kind: InvalidValue }")

    @property
    def dotted_string(self): return self._s

    @property
    def _name(self): return _oids.NAMES.get(self._s, "Unknown OID")

    def __repr__(self): return f"<ObjectIdentifier(oid={self._s}, name={self._name})>"

    def __eq__(self, other): return self._s == other._s if isinstance(other, ObjectIdentifier) else NotImplemented

    def __hash__(self): return hash(self._s)

    def __deepcopy__(self, memo): return self


def _oid_names(): return {ObjectIdentifier(k): v for k, v in _oids.NAMES.items()}
