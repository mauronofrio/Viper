"""Signatures of certificates and of what is like them: which algorithm, made and checked."""
from cryptography.hazmat.bindings._rust import _der, _pkey
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import exact, number
from cryptography.hazmat.bindings._rust._der import Record
from cryptography.hazmat.bindings._rust._names import oid
from cryptography.hazmat.bindings._rust._pem import _quoted
from cryptography.hazmat.bindings._rust._pkey import algorithm

_HASHES = {"sha224": "SHA224", "sha256": "SHA256", "sha384": "SHA384", "sha512": "SHA512", "sha3-224": "SHA3_224", "sha3-256": "SHA3_256", "sha3-384": "SHA3_384", "sha3-512": "SHA3_512"}
_names = {v: k for k, v in _HASHES.items()}
HASH_OIDS = {getattr(o, n + s): n for n in ("SHA1", *_names) for s in ("_OID", "_NIST_OID") if hasattr(o, n + s)}
_algorithms = {(k, n): getattr(o, f"{p}_WITH_{n}_OID") for k, p in (("rsa", "RSA"), ("ec", "ECDSA"), ("dsa", "DSA")) for n in _names if hasattr(o, f"{p}_WITH_{n}_OID")}
_kinds = {v: k for (k, _), v in _algorithms.items()} | {o.RSASSA_PSS_OID: "rsa", o.ED25519_OID: "ed25519", o.ED448_OID: "ed448", o.ML_DSA_44_OID: "mldsa44", o.ML_DSA_65_OID: "mldsa65", o.ML_DSA_87_OID: "mldsa87"}
_single = {v: k for k, v in _kinds.items() if v not in ("rsa", "ec", "dsa")}
_pkcs1 = {v for (k, _), v in _algorithms.items() if k == "rsa"} | {o.RSA_WITH_SHA1_OID, o.RSA_WITH_SHA1_ALT_OID}


def _classes(private):
    from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed448, ed25519, mldsa, rsa
    if private:
        return (rsa.RSAPrivateKey, "rsa"), (dsa.DSAPrivateKey, "dsa"), (ec.EllipticCurvePrivateKey, "ec"), (ed25519.Ed25519PrivateKey, "ed25519"), (ed448.Ed448PrivateKey, "ed448"), (mldsa.MLDSA44PrivateKey, "mldsa44"), (mldsa.MLDSA65PrivateKey, "mldsa65"), (mldsa.MLDSA87PrivateKey, "mldsa87")
    return (rsa.RSAPublicKey, "rsa"), (dsa.DSAPublicKey, "dsa"), (ec.EllipticCurvePublicKey, "ec"), (ed25519.Ed25519PublicKey, "ed25519"), (ed448.Ed448PublicKey, "ed448"), (mldsa.MLDSA44PublicKey, "mldsa44"), (mldsa.MLDSA65PublicKey, "mldsa65"), (mldsa.MLDSA87PublicKey, "mldsa87")


def kind(key, private):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        every = _classes(private)
    for c, name in every:
        if isinstance(key, c):
            return name
    raise TypeError(f"Key must be an rsa, dsa, ec, ed25519, ed448, ml-dsa-44, ml-dsa-65, or ml-dsa-87 {'private' if private else 'public'} key.")


def unsupported(text):
    from cryptography.exceptions import UnsupportedAlgorithm
    return UnsupportedAlgorithm(text)


def _hash(h):
    from cryptography.hazmat.primitives.hashes import HashAlgorithm
    if h is None:
        return None
    if not isinstance(h, HashAlgorithm):
        raise TypeError("Algorithm must be a registered hash algorithm.")
    n = _HASHES.get(exact(h.name, None, str))
    if n is None:
        raise unsupported(f"Hash algorithm {_quoted(h.name)} not supported for signatures")
    return n


def _hash_algorithm(n):
    if n is None:
        raise TypeError("Algorithm must be a registered hash algorithm, not None.")
    return algorithm(getattr(o, n + "_NIST_OID", None) or getattr(o, n + "_OID"), ())


def _salt(key, h, p):
    from cryptography.hazmat.primitives.asymmetric import padding
    s = p._salt_length
    if isinstance(s, padding._MaxLength):
        s = padding.calculate_max_pss_salt_length(key, h)
    elif isinstance(s, padding._DigestLength):
        s = h.digest_size
    elif not isinstance(s, int):
        raise TypeError("salt_length must be an int, MaxLength, or DigestLength.")
    return number(s, None, 16)


def signature_algorithm(key, h, p):
    from cryptography.hazmat.primitives.asymmetric import padding
    k, n = kind(key, True), _hash(h)
    if isinstance(p, padding.PSS):
        a = _hash_algorithm(n)
        salt = _salt(key, h, p)
        return algorithm(o.RSASSA_PSS_OID, Record(hash_algorithm=a, mask_gen_algorithm=Record(oid=o.MGF1_OID, params=_hash_algorithm(_hash(p._mgf._algorithm))), salt_length=salt, _trailer_field=None))
    if k in _single:
        if n is not None:
            raise ValueError("Algorithm must be None when signing via " + ("ed25519 or ed448" if k[0] == "e" else "ml-dsa-44, ml-dsa-65, or ml-dsa-87"))
        return algorithm(_single[k])
    if n is None:
        raise TypeError("Algorithm must be a registered hash algorithm, not None.")
    if (k, n) not in _algorithms:
        raise unsupported("SHA3 hashes are not supported with DSA keys")
    return algorithm(_algorithms[k, n], () if k == "rsa" else None)


def sign(key, h, p, deterministic, data):
    k = kind(key, True)
    if k == "ec":
        from cryptography.hazmat.primitives.asymmetric.ec import ECDSA
        s = key.sign(data, ECDSA(h, bool(deterministic)))
    elif k == "rsa":
        from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
        s = key.sign(data, PKCS1v15() if p is None else p, h)
    elif k == "dsa":
        s = key.sign(data, h)
    else:
        s = key.sign(data)
    return exact(s, None)


def _named_hash(i):
    from cryptography.hazmat.primitives import hashes
    if i not in HASH_OIDS:
        raise unsupported(f"Signature algorithm OID: {i} not recognized")
    return getattr(hashes, HASH_OIDS[i])()


def _pss(a):
    if a.params is None:
        raise ValueError("Invalid RSA PSS parameters")
    return a.params


def hash_of(a):
    """The hash of a signature algorithm, or None when it is part of it."""
    return _named_hash(_pss(a).hash_algorithm.oid) if a.oid == o.RSASSA_PSS_OID else listed_hash(a)


def listed_hash(a):
    from cryptography.hazmat._oid import _SIG_OIDS_TO_HASH
    i = oid(a.oid)
    if i not in _SIG_OIDS_TO_HASH:
        raise unsupported(f"Signature algorithm OID: {a.oid} not recognized")
    return _SIG_OIDS_TO_HASH[i]


def parameters_of(a):
    from cryptography.hazmat.primitives.asymmetric import ec, padding
    if a.oid == o.RSASSA_PSS_OID:
        p = _pss(a)
        m = p.mask_gen_algorithm
        if m.oid != o.MGF1_OID:
            raise ValueError(f"Unsupported mask generation OID: {m.oid}")
        return padding.PSS(padding.MGF1(_named_hash(m.params.oid)), p.salt_length)
    if a.oid in _pkcs1:
        return padding.PKCS1v15()
    return ec.ECDSA(hash_of(a)) if _kinds.get(a.oid) == "ec" else None


def verify(key, a, signature, data):
    k = kind(key, False)
    if a.oid not in _kinds:
        raise ValueError("Unsupported signature algorithm")
    if k != _kinds[a.oid]:
        raise ValueError("Signature algorithm does not match issuer key type")
    p, h = parameters_of(a), hash_of(a)
    if k == "rsa":
        key.verify(signature, data, p, h)
    elif k == "ec":
        key.verify(signature, data, p)
    elif k == "dsa":
        key.verify(signature, data, h)
    else:
        key.verify(signature, data)
