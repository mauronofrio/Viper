"""Keys: the formats they are read from and written to, and what those of every kind have in common."""
import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust import _der, _pem
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import _note, buf, exact, unsupported
from cryptography.hazmat.bindings._rust._der import ANY, BITS, NULL, OCTETS, OID, SEQ, U8, U16, U32, U64, UINT, Bad, Choice, Default, DefinedBy, Explicit, Implicit, Opt, Raw, Record, SequenceOf, SetOf, Struct, uint
from cryptography.hazmat.bindings._rust._serial import Encoding, PrivateFormat, PublicFormat

# Structures. The table of algorithms refers to them, and some of them to it.
_params = {}
ALGORITHM = Struct("AlgorithmIdentifier", oid=OID, params=DefinedBy("oid", _params, True))


def algorithm(oid, params=None): return Record(oid=oid, params=params)


_curve = Struct("Curve", a=OCTETS, b=OCTETS, seed=Opt(BITS))
_field = Struct("FieldID", field_type=OID, parameters=DefinedBy("field_type", {o.PRIME_FIELD_OID: UINT, o.CHARACTERISTIC_TWO_FIELD_OID: SEQ}, False))
_domain = Struct("SpecifiedECDomain", version=U8, field_id=_field, curve=_curve, base=OCTETS, order=UINT, cofactor=Opt(U8))
EC_PARAMETERS = Choice("EcParameters", NamedCurve=OID, ImplicitCurve=NULL, SpecifiedCurve=_domain)
MASK = Struct("MaskGenAlgorithm", oid=OID, params=ALGORITHM)
_sha1 = algorithm(o.SHA1_OID, ())
PSS = Struct("RsaPssParameters", hash_algorithm=Default(Explicit(0, ALGORITHM), _sha1), mask_gen_algorithm=Default(Explicit(1, MASK), Record(oid=o.MGF1_OID, params=_sha1)), salt_length=Default(Explicit(2, U16), 20), _trailer_field=Opt(Explicit(3, U8)))
_dss = Struct("DssParams", p=UINT, q=UINT, g=UINT)
DH_BASIC = Struct("BasicDHParams", p=UINT, g=UINT, private_value_length=Opt(U32))
_dhx = Struct("DHXParams", p=UINT, g=UINT, q=UINT, j=Opt(UINT), validation_params=Opt(SEQ))
DH_X942 = Struct("DHParams", p=UINT, g=UINT, q=Opt(UINT))
_pbes2 = Struct("PBES2Params", key_derivation_func=ALGORITHM, encryption_scheme=ALGORITHM)
_pbkdf2 = Struct("PBKDF2Params", salt=OCTETS, iteration_count=U64, key_length=Opt(U64), prf=Default(ALGORITHM, algorithm(o.HMAC_WITH_SHA1_OID, ())))
_scrypt = Struct("ScryptParams", salt=OCTETS, cost_parameter=U64, block_size=U64, parallelization_parameter=U64, key_length=Opt(U32))
_pbe = Struct("PbeParams", salt=Raw(4, 8), iterations=U64)
_pbe12 = Struct("Pkcs12PbeParams", salt=OCTETS, iterations=U64)
_rc2 = Struct("Rc2CbcParams", version=Opt(U32), iv=Raw(4, 8))
for _n in ("SHA1", "SHA224", "SHA256", "SHA384", "SHA512", "SHA3_224", "SHA3_256", "SHA3_384", "SHA3_512", "SHA3_224_NIST", "SHA3_256_NIST", "SHA3_384_NIST", "SHA3_512_NIST", "RSA", "RSA_WITH_SHA1", "RSA_WITH_SHA1_ALT", "RSA_WITH_SHA224", "RSA_WITH_SHA256",
           "RSA_WITH_SHA384", "RSA_WITH_SHA512", "RSA_WITH_SHA3_224", "RSA_WITH_SHA3_256", "RSA_WITH_SHA3_384", "RSA_WITH_SHA3_512", "HMAC_WITH_SHA1", "HMAC_WITH_SHA224", "HMAC_WITH_SHA256", "HMAC_WITH_SHA384", "HMAC_WITH_SHA512"):
    _params[getattr(o, _n + "_OID")] = Opt(NULL)
for _n in ("ED25519", "ED448", "ML_DSA_44", "ML_DSA_65", "ML_DSA_87", "X25519", "X448", "ML_KEM_768", "ML_KEM_1024", "UNSIGNED", "ECDSA_WITH_SHA224", "ECDSA_WITH_SHA256", "ECDSA_WITH_SHA384", "ECDSA_WITH_SHA512", "ECDSA_WITH_SHA3_224", "ECDSA_WITH_SHA3_256",
           "ECDSA_WITH_SHA3_384", "ECDSA_WITH_SHA3_512", "DSA_WITH_SHA224", "DSA_WITH_SHA256", "DSA_WITH_SHA384", "DSA_WITH_SHA512"):
    _params[getattr(o, _n + "_OID")] = None
_params.update({o.EC_OID: EC_PARAMETERS, o.RSASSA_PSS_OID: Opt(PSS), o.DSA_OID: _dss, o.DH_OID: _dhx, o.DH_KEY_AGREEMENT_OID: DH_BASIC, o.PBES2_OID: _pbes2, o.PBKDF2_OID: _pbkdf2, o.SCRYPT_OID: _scrypt, o.AES_128_CBC_OID: Raw(4, 16), o.AES_192_CBC_OID: Raw(4, 16),
                o.AES_256_CBC_OID: Raw(4, 16), o.DES_EDE3_CBC_OID: Raw(4, 8), o.RC2_CBC: _rc2, o.PBE_WITH_MD5_AND_DES_CBC: _pbe, o.PBE_WITH_SHA_AND_128_BIT_RC4: _pbe12, o.PBE_WITH_SHA_AND_3KEY_TRIPLEDES_CBC: _pbe12, o.PBE_WITH_SHA_AND_40_BIT_RC2_CBC: _pbe12})

SPKI = Struct("SubjectPublicKeyInfo", algorithm=ALGORITHM, subject_public_key=BITS)
ATTRIBUTE = Struct("Attribute", type_id=OID, values=SetOf(_der.TLV))
_pkcs8 = Struct("PrivateKeyInfo", version=U8, algorithm=ALGORITHM, private_key=OCTETS, attributes=Opt(Implicit(0, SetOf(ATTRIBUTE))), public_key=Opt(Implicit(1, BITS)))
ENCRYPTED = Struct("EncryptedPrivateKeyInfo", encryption_algorithm=ALGORITHM, encrypted_data=OCTETS)
_ec = Struct("EcPrivateKey", version=U8, private_key=OCTETS, parameters=Opt(Explicit(0, EC_PARAMETERS)), public_key=Opt(Explicit(1, BITS)))
_rsa = Struct("RsaPrivateKey", version=U8, n=UINT, e=UINT, d=UINT, p=UINT, q=UINT, dmp1=UINT, dmq1=UINT, iqmp=UINT, other_prime_infos=Opt(SequenceOf(SEQ, 1)))
_rsa_public = Struct("Pkcs1RsaPublicKey", n=UINT, e=UINT)
_dsa = Struct("DsaPrivateKey", version=U8, p=UINT, q=UINT, g=UINT, pub_key=UINT, priv_key=UINT)
SIGNATURE = Struct("DssSignature", r=UINT, s=UINT)

_curves = {o.EC_SECP192R1: "prime192v1", o.EC_SECP224R1: "secp224r1", o.EC_SECP256R1: "prime256v1", o.EC_SECP384R1: "secp384r1", o.EC_SECP521R1: "secp521r1", o.EC_SECP256K1: "secp256k1", o.EC_BRAINPOOLP224R1: "brainpoolP224r1", o.EC_BRAINPOOLP256R1: "brainpoolP256r1",
           o.EC_BRAINPOOLP320R1: "brainpoolP320r1", o.EC_BRAINPOOLP384R1: "brainpoolP384r1", o.EC_BRAINPOOLP512R1: "brainpoolP512r1"}
_curve_oids = {v: k for k, v in _curves.items()}
_raw = {o.ED25519_OID: "ED25519", o.ED448_OID: "ED448", o.X25519_OID: "X25519", o.X448_OID: "X448"}
_seeded = {o.ML_KEM_768_OID: "ML-KEM-768", o.ML_KEM_1024_OID: "ML-KEM-1024", o.ML_DSA_44_OID: "ML-DSA-44", o.ML_DSA_65_OID: "ML-DSA-65", o.ML_DSA_87_OID: "ML-DSA-87"}
_oid_of = {v: k for k, v in [*_raw.items(), *_seeded.items()]}
_seed = {"K": Choice("MlKemPrivateKey", Seed=Implicit(0, Raw(4, 64))), "D": Choice("MlDsaPrivateKey", Seed=Implicit(0, Raw(4, 32)))}


# Numbers
def big(n):
    """The bytes of a number, as the original has them made."""
    return n.to_bytes(n.bit_length() // 8 + 1, "big")


def number(b): return int.from_bytes(b, "big")


def bits(b): return number(b).bit_length()


# Loading. A key that has been read is its kind, its handle and, for elliptic curves, the name OpenSSL has for the curve.
def _invalid(): return ValueError("Invalid key")


def _no_curve(name): return unsupported(f"Curve {name} is not supported", "UNSUPPORTED_ELLIPTIC_CURVE")


def _no_key(oid): return unsupported(f"Unknown key type: {oid}", "UNSUPPORTED_PUBLIC_KEY_ALGORITHM")


_domains = {}


def _find_curve(params):
    kind, v = params
    if kind == "NamedCurve":
        name = _curves.get(v)
        if name is None or _ckeys.ec_curve(name) is None:
            raise _no_curve(v)
        return name
    if kind == "SpecifiedCurve":
        if not _domains:
            for name in ("prime256v1", "secp384r1", "secp521r1", "brainpoolP224r1", "brainpoolP256r1", "brainpoolP320r1", "brainpoolP384r1", "brainpoolP512r1"):
                if _ckeys.ec_curve(name) is not None:
                    p, a, b, base, order, seed = _ckeys.ec_domain(name)
                    for s in (None, (seed, 0)) if name[0] != "b" else (None,):
                        r = Record(version=1, field_id=Record(field_type=o.PRIME_FIELD_OID, parameters=uint(p)), curve=Record(a=a.rjust(len(p), b"\0"), b=b.rjust(len(p), b"\0"), seed=s), base=base, order=uint(order), cofactor=1)
                        _domains[_domain.dump(r)] = name
        name = _domains.get(_domain.dump(v))
        if name is not None:
            return name
    raise unsupported("ECDSA keys with explicit parameters are only supported when they map to secp256r1, secp384r1, secp521r1, brainpoolP224r1, brainpoolP256r1, brainpoolP320r1, brainpoolP384r1, or brainpoolP512r1. No custom curves are supported.", "UNSUPPORTED_ELLIPTIC_CURVE")


def _read_ec(data, outer=None):
    k = _der.parse(_ec, data)
    if k.version != 1 or outer is not None and k.parameters is not None and outer != k.parameters or outer is None and k.parameters is None:
        raise _invalid()
    curve = _find_curve(outer or k.parameters)
    if len(k.private_key) != (_ckeys.ec_curve(curve) + 7) // 8:
        raise ValueError("EC private key is not encoded properly: private key value is too short. Please file an issue at https://github.com/pyca/cryptography/issues explaining how your private key was created.")
    if k.public_key is None:
        point = _ckeys.ec_multiply(curve, k.private_key)
    else:
        point = None if k.public_key[1] else _ckeys.ec_point(curve, k.public_key[0])
    h = None if point is None else _ckeys.ec(curve, point, k.private_key)
    if h is None or isinstance(h, str):
        raise _invalid()
    return "EC", h, curve


def _read_rsa(data):
    k = _der.parse(_rsa, data)
    if k.version != 0 or k.other_prime_infos is not None:
        raise _invalid()
    return "RSA", _ckeys.rsa(k.n, k.e, k.d, k.p, k.q, k.dmp1, k.dmq1, k.iqmp), None


def _read_dsa(data):
    k = _der.parse(_dsa, data)
    y = None if k.version != 0 else _ckeys.power(k.g, k.priv_key, k.p)
    if y is None or number(y) != number(k.pub_key):
        raise _invalid()
    return "DSA", _ckeys.dsa(k.p, k.q, k.g, k.pub_key, k.priv_key), None


def _read_private(data):
    k = _der.parse(_pkcs8, data)
    if not (k.version == 0 and k.public_key is None or k.version == 1):
        raise _invalid()
    r = _private_of(k)
    if k.public_key is not None and not _ckeys.same(r[1], read_public(Record(algorithm=k.algorithm, subject_public_key=k.public_key))[1]):
        raise _invalid()
    return r


def _private_of(k):
    oid, params, data = k.algorithm.oid, k.algorithm.params, k.private_key
    if oid == o.RSA_OID or oid == o.RSASSA_PSS_OID:
        return _read_rsa(data)
    if oid == o.EC_OID:
        return _read_ec(data, params)
    if oid == o.DSA_OID:
        x = _der.parse(UINT, data)
        n = bits(params.p)
        y = None if n > 4096 or bits(params.g) > n or bits(x) > n else _ckeys.power(params.g, x, params.p)
        if y is None:
            raise _invalid()
        return "DSA", _ckeys.dsa(params.p, params.q, params.g, y, x), None
    if oid == o.DH_OID or oid == o.DH_KEY_AGREEMENT_OID:
        x = _der.parse(UINT, data)
        if bits(params.p) < 512:
            raise _invalid()
        return "DH", _ckeys.dh(params.p, params.q if oid == o.DH_OID else None, params.g, None, x), None
    if oid in _raw:
        x = _der.parse(OCTETS, data)
        return _raw[oid], _made(_ckeys.raw(_raw[oid], True, x)), None
    if oid in _seeded and _ckeys.has(_seeded[oid]):
        n = _seeded[oid]
        x = _der.parse(_seed[n[3]], data)[1]
        return n, _made(_ckeys.seed(n, x)), None
    raise _no_key(oid)


def _made(h):
    """A handle, or the error of OpenSSL when it has not made one."""
    if h is None:
        _crypt.fail()
    return h


def read_public(k):
    """The key in a SubjectPublicKeyInfo."""
    (data, pad), oid, params = k.subject_public_key, k.algorithm.oid, k.algorithm.params
    if pad:
        raise _invalid()
    if oid == o.EC_OID:
        curve = _find_curve(params)
        point = _ckeys.ec_point(curve, data)
        h = None if point is None else _ckeys.ec(curve, point, None)
        if h is None or isinstance(h, str):
            raise _invalid()
        return "EC", h, curve
    if oid == o.RSA_OID or oid == o.RSASSA_PSS_OID:
        return _read_rsa_public(data)
    if oid == o.DSA_OID:
        return "DSA", _ckeys.dsa(params.p, params.q, params.g, _der.parse(UINT, data), None), None
    if oid == o.DH_OID or oid == o.DH_KEY_AGREEMENT_OID:
        return "DH", _ckeys.dh(params.p, params.q if oid == o.DH_OID else None, params.g, _der.parse(UINT, data), None), None
    n = _raw.get(oid) or _seeded.get(oid)
    if n is None or oid in _seeded and not _ckeys.has(n):
        raise _no_key(oid)
    h = _ckeys.raw(n, False, data)
    if h is None:
        raise _invalid()
    return n, h, None


def _read_rsa_public(data):
    k = _der.parse(_rsa_public, data)
    return "RSA", _ckeys.rsa(k.n, k.e, None), None


def _unknown_cipher(oid): return ValueError(f"Unknown key encryption algorithm: {oid}")


def pkcs12_key(digest, password, salt, kind, count, size):
    return _ckeys.pkcs12(digest, (password + "\0").encode("utf-16-be"), salt, kind, str(count), size)


_pbe_ciphers = {o.PBE_WITH_SHA_AND_3KEY_TRIPLEDES_CBC: ("DES-EDE3-CBC", 24, 8), o.PBE_WITH_SHA_AND_40_BIT_RC2_CBC: ("RC2-40-CBC", 5, 8), o.PBE_WITH_SHA_AND_128_BIT_RC4: ("RC4", 16, 1)}
_pbes2_ciphers = {o.DES_EDE3_CBC_OID: ("DES-EDE3-CBC", 24), o.AES_128_CBC_OID: ("AES-128-CBC", 16), o.AES_192_CBC_OID: ("AES-192-CBC", 24), o.AES_256_CBC_OID: ("AES-256-CBC", 32), o.RC2_CBC: ("RC2-CBC", 16)}
_prfs = {o.HMAC_WITH_SHA1_OID: "sha1", o.HMAC_WITH_SHA224_OID: "sha224", o.HMAC_WITH_SHA256_OID: "sha256", o.HMAC_WITH_SHA384_OID: "sha384", o.HMAC_WITH_SHA512_OID: "sha512"}


def _wrong(): return ValueError("Incorrect password, could not decrypt key")


def _needs_password(password):
    if not password:
        raise TypeError("Password was not given but private key is encrypted")


def decrypt(info, password):
    """What is in an EncryptedPrivateKeyInfo."""
    _needs_password(password)
    oid, p, data = info.encryption_algorithm.oid, info.encryption_algorithm.params, info.encrypted_data
    if oid == o.PBE_WITH_MD5_AND_DES_CBC:
        k = _ckeys.chain("md5", password, p.salt, str(p.iterations), 16)
        r = _crypt.whole("DES-CBC", False, k[:8], k[8:], data)
    elif oid in _pbe_ciphers:
        name, size, block = _pbe_ciphers[oid]
        try:
            text = password.decode()
        except UnicodeDecodeError:
            raise _wrong() from None
        k, iv = (pkcs12_key("sha1", text, p.salt, i, p.iterations, n) for i, n in ((1, size), (2, block)))
        r = _crypt.whole(name, False, k, iv, data)
    elif oid == o.PBES2_OID:
        scheme, kdf = p.encryption_scheme, p.key_derivation_func
        if scheme.oid not in _pbes2_ciphers:
            raise _unknown_cipher(scheme.oid)
        name, size = _pbes2_ciphers[scheme.oid]
        iv = scheme.params
        if scheme.oid == o.RC2_CBC:
            if iv.version != 58:
                raise _invalid()
            iv = iv.iv
        q = kdf.params
        if kdf.oid == o.PBKDF2_OID:
            if q.prf.oid not in _prfs:
                raise _unknown_cipher(q.prf.oid)
            if q.iteration_count < 1:
                raise _invalid()
            k = _crypt.pbkdf2(_prfs[q.prf.oid], password, q.salt, q.iteration_count, size)
        elif kdf.oid == o.SCRYPT_OID:
            k = _made(_crypt.scrypt(password, q.salt, q.cost_parameter, q.block_size, q.parallelization_parameter, size)) if max(q.cost_parameter, q.block_size, q.parallelization_parameter) >> 63 == 0 else _made(None)
        else:
            raise _unknown_cipher(kdf.oid)
        r = _crypt.whole(name, False, k, iv, data)
    else:
        raise _unknown_cipher(oid)
    if r is None:
        raise _wrong()
    return r


def read_encrypted(data, password): return _read_private(decrypt(_der.parse(ENCRYPTED, data), password))


def _not_encrypted(): return TypeError("Password was given but private key is not encrypted.")


def _not_read(e):
    return ValueError("Could not deserialize key data. The data may be in an incorrect format, it may be encrypted with an unsupported algorithm, or it may be an unsupported key type (e.g. EC curves with explicit parameters). Details: " + str(e))


def private_from_der(data, password, skip=False):
    for f in (_read_private, _read_ec, _read_rsa, _read_dsa):
        try:
            k = f(data)
        except Bad:
            continue
        if password is not None:
            raise _not_encrypted()
        break
    else:
        try:
            k = read_encrypted(data, password)
        except Bad as e:
            raise _not_read(e) from None
    return private(k, skip)


_pem_ciphers = {"AES-128-CBC": (16, 16), "AES-256-CBC": (32, 16), "DES-EDE3-CBC": (24, 8)}
_old = {"RSA PRIVATE KEY": _read_rsa, "EC PRIVATE KEY": _read_ec, "DSA PRIVATE KEY": _read_dsa}


def _decrypt_pem(p, password):
    kind = p.header("Proc-Type")
    if kind is None:
        return p.data, False
    if kind != "4,ENCRYPTED":
        raise ValueError("Proc-Type PEM header is not valid, key could not be decrypted.")
    info = p.header("DEK-Info")
    if info is None:
        raise ValueError("Encrypted PEM doesn't have a DEK-Info header.")
    name, comma, iv = info.partition(",")
    if not comma:
        raise ValueError("Encrypted PEM's DEK-Info header is not valid.")
    _needs_password(password)
    if name not in _pem_ciphers:
        raise ValueError("Key encrypted with unknown cipher.")
    size, block = _pem_ciphers[name]
    if len(iv.encode()) != block * 2 or not all(c in "0123456789abcdefABCDEF" for c in iv):
        raise ValueError("DEK-Info IV is not valid hex or has the wrong length")
    iv = bytes.fromhex(iv)
    r = _crypt.whole(name, False, _ckeys.chain("md5", password, iv[:8], "1", size), iv, p.data)
    if r is None:
        raise _wrong()
    return r, True


def private_from_pem(data, password, skip=False):
    p = _pem.find(data, ("PRIVATE KEY", "ENCRYPTED PRIVATE KEY", *_old), "Valid PEM but no BEGIN/END delimiters for a private key found. Are you sure this is a private key?")
    data, used = _decrypt_pem(p, password)
    try:
        if p.tag in _old:
            try:
                k = _old[p.tag](data)
            except Exception as e:
                e = _not_read(e) if isinstance(e, Bad) else e
                e.add_note("If your key is in PKCS#8 format, you must use BEGIN/END PRIVATE KEY PEM delimiters")
                raise e from None
        elif p.tag == "PRIVATE KEY":
            k = _read_private(data)
        else:
            used, k = True, read_encrypted(data, password)
    except Bad as e:
        raise _not_read(e) from None
    if password is not None and not used:
        raise _not_encrypted()
    return private(k, skip)


def _module(kind):
    """The module with the classes of a kind of key."""
    from cryptography.hazmat.bindings._rust import openssl
    return {"RSA": openssl.rsa, "EC": openssl.ec, "DSA": openssl.dsa, "DH": openssl.dh, "ED25519": openssl.ed25519, "ED448": openssl.ed448, "X25519": openssl.x25519, "X448": openssl.x448}.get(kind) or (openssl.mldsa if kind[3] == "D" else openssl.mlkem)


def private(k, skip=False): return _module(k[0])._private(*k, skip)


def public(k): return _module(k[0])._public(*k)


def _some_public(first, second, data):
    """What the first way reads, or the second; the error is of the first."""
    try:
        return first(data), False
    except Exception as e:
        try:
            return second(data), True
        except Exception:
            raise (_not_read(e) if isinstance(e, Bad) else e) from None


def _read_spki(data): return read_public(_der.parse(SPKI, data))


def public_from_der(data): return public(_some_public(_read_spki, _read_rsa_public, data)[0])


def public_from_pem(data):
    p = _pem.parse(data)
    if p.tag == "RSA PUBLIC KEY":
        k, second = _some_public(_read_rsa_public, _read_spki, p.data)
        if second and k[0] != "RSA":
            raise ValueError("Incorrect PEM delimiter for key type.")
    elif p.tag == "PUBLIC KEY":
        try:
            k = _read_spki(p.data)
        except Bad as e:
            raise _not_read(e) from None
    else:
        raise ValueError("Valid PEM but no BEGIN PUBLIC KEY/END PUBLIC KEY delimiters. Are you sure this is a public key?")
    return public(k)


def public_from_info(k):
    """The key of a SubjectPublicKeyInfo that has been read already."""
    try:
        return public(read_public(k))
    except Bad as e:
        raise _not_read(e) from None


# Writing
def _dh_algorithm(p, q, g):
    if q is None:
        return algorithm(o.DH_KEY_AGREEMENT_OID, Record(p=uint(p), g=uint(g)))
    return algorithm(o.DH_OID, Record(p=uint(p), g=uint(g), q=uint(q)))


def _old_der(k, curve=True):
    """A private key in the format of its kind alone."""
    if k._kind == "RSA":
        return _rsa.dump(Record(version=0, **{n: uint(x) for n, x in zip(("n", "e", "d", "p", "q", "dmp1", "dmq1", "iqmp"), _ckeys.rsa_parts(k._h))}))
    if k._kind == "DSA":
        return _dsa.dump(Record(version=0, **{n: uint(x) for n, x in zip(("p", "q", "g", "pub_key", "priv_key"), _ckeys.dsa_parts(k._h))}))
    point, x = _ckeys.ec_parts(k._h, False)
    return _ec.dump(Record(version=1, private_key=x.rjust((_ckeys.ec_curve(k._name) + 7) // 8, b"\0"), parameters=("NamedCurve", _curve_oids[k._name]) if curve else None, public_key=(point, 0)))


def private_der(k):
    n = k._kind
    if n == "RSA":
        a, x = algorithm(o.RSA_OID, ()), _old_der(k)
    elif n == "EC":
        a, x = algorithm(o.EC_OID, ("NamedCurve", _curve_oids[k._name])), _old_der(k, False)
    elif n == "DSA":
        p, q, g, _, x = map(uint, _ckeys.dsa_parts(k._h))
        a, x = algorithm(o.DSA_OID, Record(p=p, q=q, g=g)), UINT.dump(x)
    elif n == "DH":
        p, q, g, _, x = _ckeys.dh_parts(k._h)
        a, x = _dh_algorithm(p, q, g), UINT.dump(uint(x))
    elif n[2:3] == "-":
        a, x = algorithm(_oid_of[n]), _seed[n[3]].dump(("Seed", _ckeys.seed_bytes(k._h)))
    else:
        a, x = algorithm(_oid_of[n]), OCTETS.dump(_ckeys.raw_bytes(k._h, True))
    return _pkcs8.dump(Record(version=0, algorithm=a, private_key=x))


def public_der(k):
    n = k._kind
    if n == "RSA":
        a, x = algorithm(o.RSA_OID, ()), _rsa_public_der(k)
    elif n == "EC":
        a, x = algorithm(o.EC_OID, ("NamedCurve", _curve_oids[k._name])), _ckeys.ec_parts(k._h, False)[0]
    elif n == "DSA":
        p, q, g, y = map(uint, _ckeys.dsa_parts(k._h)[:4])
        a, x = algorithm(o.DSA_OID, Record(p=p, q=q, g=g)), UINT.dump(y)
    elif n == "DH":
        p, q, g, y, _ = _ckeys.dh_parts(k._h)
        a, x = _dh_algorithm(p, q, g), UINT.dump(uint(y))
    else:
        a, x = algorithm(_oid_of[n]), _ckeys.raw_bytes(k._h, False)
    return SPKI.dump(Record(algorithm=a, subject_public_key=(x, 0)))


def _rsa_public_der(k):
    n, e = _ckeys.rsa_parts(k._h)[:2]
    return _rsa_public.dump(Record(n=uint(n), e=uint(e)))


def pbes2(count, salt, iv): return algorithm(o.PBES2_OID, Record(key_derivation_func=algorithm(o.PBKDF2_OID, Record(salt=salt, iteration_count=count, prf=algorithm(o.HMAC_WITH_SHA256_OID, ()))), encryption_scheme=algorithm(o.AES_256_CBC_OID, iv)))


def pbes2_encrypt(password, count, salt, iv, data): return _made(_crypt.whole("AES-256-CBC", True, _crypt.pbkdf2("sha256", password, salt, count, 32), iv, data))


def _encrypted_der(k, password):
    salt, iv = _crypt.random(16), _crypt.random(16)
    return ENCRYPTED.dump(Record(encryption_algorithm=pbes2(2048, salt, iv), encrypted_data=pbes2_encrypt(password, 2048, salt, iv, private_der(k))))


def _encrypted_pem(tag, data, password):
    if not password:
        return _pem.Pem(tag, data).encode()
    iv = _crypt.random(16)
    return _pem.Pem(tag, _made(_crypt.whole("AES-256-CBC", True, _ckeys.chain("md5", password, iv[:8], "1", 32), iv, data)), (("Proc-Type", "4,ENCRYPTED"), ("DEK-Info", "AES-256-CBC," + iv.hex().upper()))).encode()


def private_bytes(k, encoding, format, encryption, ssh, raw):
    from cryptography.hazmat.primitives import _serialization as s
    exact(encoding, "encoding", Encoding)
    exact(format, "format", PrivateFormat)
    if not isinstance(encryption, s.KeySerializationEncryption):
        raise TypeError("Encryption algorithm must be a KeySerializationEncryption instance")
    plain = isinstance(encryption, s.NoEncryption)
    if raw and (encoding is Encoding.Raw or format is PrivateFormat.Raw):
        if encoding is not Encoding.Raw or format is not PrivateFormat.Raw or not plain:
            raise ValueError("When using Raw both encoding and format must be Raw and encryption_algorithm must be NoEncryption()")
        return _ckeys.raw_bytes(k._h, True)
    if plain:
        password = b""
    elif isinstance(encryption, s.BestAvailableEncryption) or isinstance(encryption, s._KeySerializationEncryption) and encryption._format is format:
        password = exact(encryption.password, None)
    else:
        raise ValueError("Unsupported encryption type")
    if len(password) > 1023:
        raise ValueError("Passwords longer than 1023 bytes are not supported by this backend")
    if format is PrivateFormat.PKCS8:
        return _pem.encoded("ENCRYPTED PRIVATE KEY", _encrypted_der(k, password), encoding) if password else _pem.encoded("PRIVATE KEY", private_der(k), encoding)
    if format is PrivateFormat.TraditionalOpenSSL and k._kind in ("RSA", "DSA", "EC"):
        if encoding is Encoding.PEM:
            return _encrypted_pem(k._kind + " PRIVATE KEY", _old_der(k), password)
        if encoding is Encoding.DER:
            if password:
                raise ValueError("Encryption is not supported for DER encoded traditional OpenSSL keys")
            return _old_der(k)
    if ssh and format is PrivateFormat.OpenSSH:
        if encoding is Encoding.PEM:
            from cryptography.hazmat.primitives.serialization import ssh as m
            return _pem.encoded("OPENSSH PRIVATE KEY", m._serialize_ssh_private_key(k, password, encryption), encoding)
        raise ValueError("OpenSSH private key format can only be used with PEM encoding")
    raise ValueError("format is invalid with this key")


def public_bytes(k, encoding, format, ssh, raw):
    exact(encoding, "encoding", Encoding)
    exact(format, "format", PublicFormat)
    if raw and (encoding is Encoding.Raw or format is PublicFormat.Raw):
        if encoding is not Encoding.Raw or format is not PublicFormat.Raw:
            raise ValueError("When using Raw both encoding and format must be Raw")
        return _ckeys.raw_bytes(k._h, False)
    if format is PublicFormat.SubjectPublicKeyInfo:
        return _pem.encoded("PUBLIC KEY", public_der(k), encoding)
    if k._kind == "EC" and encoding is Encoding.X962:
        if format is not PublicFormat.CompressedPoint and format is not PublicFormat.UncompressedPoint:
            raise ValueError("X962 encoding must be used with CompressedPoint or UncompressedPoint format")
        return _ckeys.ec_parts(k._h, format is PublicFormat.CompressedPoint)[0]
    if k._kind == "RSA" and format is PublicFormat.PKCS1:
        return _pem.encoded("RSA PUBLIC KEY", _rsa_public_der(k), encoding)
    if ssh and format is PublicFormat.OpenSSH:
        if encoding is Encoding.OpenSSH:
            from cryptography.hazmat.primitives.serialization import ssh as m
            return m.serialize_ssh_public_key(k)
        raise ValueError("OpenSSH format must be used with OpenSSH encoding")
    raise ValueError("format is invalid with this key")


# Classes
def cannot_make(cls, *args, **kwargs): raise TypeError(f"cannot create '{cls.__module__}.{cls.__qualname__}' instances")


class Key:
    """A handle and, in _kind, what it is of. They are made by new()."""
    __slots__ = ("_h",)
    _kind, _ssh, _is_raw = None, True, False
    __new__ = cannot_make

    @classmethod
    def new(cls, h):
        k = object.__new__(cls)
        k._h = h
        return k

    def __copy__(self): return self

    def __deepcopy__(self, memo): return self


class Private(Key):
    __slots__ = ()

    def private_bytes(self, encoding, format, encryption_algorithm): return private_bytes(self, encoding, format, encryption_algorithm, self._ssh, self._is_raw)


class Public(Key):
    __slots__ = ()

    def public_bytes(self, encoding, format): return public_bytes(self, encoding, format, self._ssh, self._is_raw)

    def __eq__(self, other): return _ckeys.same(self._h, other._h) if type(other) is type(self) else NotImplemented

    __hash__ = None


def invalid_signature():
    from cryptography.exceptions import InvalidSignature
    return InvalidSignature()


def digested(data, algorithm):
    """The digest to sign and its algorithm; the data may be one already."""
    from cryptography.hazmat.primitives.asymmetric.utils import Prehashed
    if isinstance(algorithm, Prehashed):
        algorithm = algorithm._algorithm
    else:
        from cryptography.hazmat.bindings._rust.openssl.hashes import Hash
        h = Hash(algorithm)
        h.update(data)
        data = h.finalize()
    if len(data) != algorithm.digest_size:
        raise ValueError("The provided data must be the same length as the hash algorithm's digest size.")
    return data, algorithm
