from cryptography.hazmat.bindings._rust import _der, _pkey
from cryptography.hazmat.bindings._rust._args import exact


def _uint(n):
    if n < 0:
        raise ValueError("Negative integers are not supported")
    return _pkey.big(n)


def parse_spki_for_data(data):
    b, pad = _der.load(_pkey.SPKI, exact(data, "data")).subject_public_key
    if pad:
        raise ValueError("Invalid public key encoding")
    return b


def decode_dss_signature(data):
    r = _der.load(_pkey.SIGNATURE, exact(data, "data"))
    return _pkey.number(r.r), _pkey.number(r.s)


def encode_dss_signature(r, s):
    exact(r, "r", int), exact(s, "s", int)
    return _pkey.SIGNATURE.dump(_der.Record(r=_uint(r), s=_uint(s)))
