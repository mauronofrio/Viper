"""PKCS #12: keys and certificates in one file, under a password."""
import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust import _der, _pkey
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust import _pkcs7 as p7
from cryptography.hazmat.bindings._rust._args import buf, exact, number
from cryptography.hazmat.bindings._rust._der import Record
from cryptography.hazmat.bindings._rust._pkey import algorithm
from cryptography.hazmat.bindings._rust._serial import Encoding, PrivateFormat
from cryptography.hazmat.bindings._rust.x509 import Certificate, load_der_x509_certificate


class PKCS12Certificate:
    __module__ = "builtins"
    __slots__ = ("_cert", "_name")

    def __init__(self, cert, friendly_name=None):
        self._cert, self._name = exact(cert, "cert", Certificate), exact(friendly_name, "friendly_name", none=True)

    @property
    def certificate(self): return self._cert

    @property
    def friendly_name(self): return self._name

    def __eq__(self, other): return self._name == other._name and self._cert == other._cert if isinstance(other, PKCS12Certificate) else NotImplemented

    def __hash__(self): return hash((self._cert, self._name))

    def __repr__(self): return f"<PKCS12Certificate({self._cert}, friendly_name={self._name!r})>"


def _bag(kind, value, name, key_id, java=False):
    a = []
    if name is not None:
        try:
            a.append(Record(_attr_id=p7.FRIENDLY_NAME, attr_values=[name.decode().encode("utf-16-be")]))
        except UnicodeDecodeError:
            raise ValueError("friendly_name must be valid UTF-8") from None
    if key_id is not None:
        a.append(Record(_attr_id=p7.LOCAL_KEY, attr_values=[key_id]))
    if java:
        a.append(Record(_attr_id=p7.JAVA_TRUST, attr_values=[o.EKU_ANY_KEY_USAGE_OID]))
    return Record(_bag_id=kind, bag_value=value, attributes=a or None)


def _cert_bag(cert, name, key_id, java=False): return _bag(p7.CERT_BAG, Record(_cert_id=p7.X509, cert_value=cert._raw), name, key_id, java)


class _Encryption:
    """What an encryption algorithm asks for. cipher: "", "PBESv1" or "PBESv2"."""
    __slots__ = ("password", "mac", "count", "cipher")

    def __init__(self, a):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives import _serialization as s
        from cryptography.hazmat.primitives.serialization.pkcs12 import PBES
        self.password, self.mac, self.count, self.cipher = b"", hashes.SHA256(), 20000, ""
        if isinstance(a, s.NoEncryption):
            return
        if isinstance(a, s._KeySerializationEncryption) and a._format is PrivateFormat.PKCS12:
            self.cipher = "PBESv1" if a._key_cert_algorithm is PBES.PBESv1SHA1And3KeyTripleDESCBC else "PBESv2"
            if a._hmac_hash is not None:
                self.mac = a._hmac_hash
            if a._kdf_rounds is not None:
                self.count = number(a._kdf_rounds, None)
        elif isinstance(a, s.BestAvailableEncryption):
            self.cipher = "PBESv2"
        else:
            raise ValueError("Unsupported key encryption type")
        self.password = exact(a.password, None)

    def text(self):
        try:
            return self.password.decode()
        except UnicodeDecodeError:
            raise ValueError("password must be valid UTF-8") from None

    def encrypt(self, data):
        """The algorithm and the data."""
        if self.cipher == "PBESv2":
            salt, iv = _crypt.random(16), _crypt.random(16)
            return _pkey.pbes2(self.count, salt, iv), _pkey.pbes2_encrypt(self.password, self.count, salt, iv, data)
        salt, password = _crypt.random(8), self.text()
        key, iv = (_pkey.pkcs12_key("sha1", password, salt, i, self.count, n) for i, n in ((1, 24), (2, 8)))
        return algorithm(o.PBE_WITH_SHA_AND_3KEY_TRIPLEDES_CBC, Record(salt=salt, iterations=self.count)), _pkey._made(_crypt.whole("DES-EDE3-CBC", True, key, iv, data))


def _serialize(bags, e):
    from cryptography.hazmat.bindings._rust.openssl.hashes import Hash
    from cryptography.hazmat.bindings._rust.openssl.hmac import HMAC
    password, contents = e.text(), []
    keys = [b for b in bags if e.cipher and b._bag_id == p7.SHROUDED_BAG]
    if e.cipher:
        plain = [b for b in bags if b._bag_id != p7.SHROUDED_BAG]
        if plain:
            a, data = e.encrypt(p7.BAGS.dump(plain))
            contents.append(p7.content(p7.ENCRYPTED_DATA, Record(version=0, encrypted_content_info=Record(content_type=p7.DATA, content_encryption_algorithm=a, encrypted_content=data))))
    if keys or not e.cipher:
        contents.append(p7.content(p7.DATA, p7.BAGS.dump(keys or bags)))
    data, salt, name = p7.CONTENTS.dump(contents), _crypt.random(8), e.mac.name
    Hash(e.mac)                                 # raises for those that OpenSSL has not
    h = HMAC(_pkey.pkcs12_key(name, password, salt, 3, 2048, e.mac.digest_size), e.mac)
    h.update(data)
    mac = Record(algorithm=algorithm(getattr(o, name.upper() + "_OID"), ()), digest=h.finalize())
    return p7.PFX.dump(Record(version=3, auth_safe=p7.content(p7.DATA, data), mac_data=Record(mac=mac, salt=salt, iterations=2048)))


def serialize_java_truststore(pkcs12_certs, encryption_algorithm):
    certs = [exact(c, "pkcs12_certs", PKCS12Certificate) for c in pkcs12_certs]
    e = _Encryption(encryption_algorithm)
    return _serialize([_cert_bag(c._cert, c._name, None, True) for c in certs], e)


def _ca(c):
    if isinstance(c, Certificate):
        return _cert_bag(c, None, None)
    if isinstance(c, PKCS12Certificate):
        return _cert_bag(c._cert, c._name, None)
    n = type(c).__name__
    raise TypeError("failed to extract enum CertificateOrPKCS12Certificate ('Certificate | PKCS12Certificate')" + "".join(
        f"\n- variant {k} ({k}): TypeError: failed to extract field CertificateOrPKCS12Certificate::{k}.0, caused by TypeError: '{n}' object is not an instance of '{k}'" for k in ("Certificate", "PKCS12Certificate")))


def serialize_key_and_certificates(name, key, cert, cas, encryption_algorithm):
    exact(name, "name", none=True)
    exact(cert, "cert", Certificate, True)
    e, bags, key_id = _Encryption(encryption_algorithm), [], None
    if cert is not None:
        if key is not None:
            from cryptography.hazmat.primitives.hashes import SHA1
            if cert.public_key() != key.public_key():
                raise ValueError("Certificate public key and provided private key do not match")
            key_id = cert.fingerprint(SHA1())
        bags.append(_cert_bag(cert, name, key_id))
    if cas is not None:
        cas = [c for c in cas]
        bags += [_ca(c) for c in cas]
    if key is not None:
        from cryptography.hazmat.primitives._serialization import NoEncryption
        der = exact(key.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption()), None)
        if e.cipher:
            a, data = e.encrypt(der)
            bags.append(_bag(p7.SHROUDED_BAG, Record(encryption_algorithm=a, encrypted_data=data), name, key_id))
        else:
            bags.append(_bag(p7.KEY_BAG, _der.load(_der.TLV, der), name, key_id))
    return _serialize(bags, e)


def _open(data, password):
    """The key, the certificate and its name, the pairs of the others."""
    data, password = buf(data), None if password is None else buf(password, "password")
    if not _ckeys.pkcs12_good(data):
        raise ValueError("Could not deserialize PKCS12 data")
    try:
        text = (password or b"").decode()
    except UnicodeDecodeError:
        raise TypeError("function takes exactly 5 arguments (0 given)") from None
    r = _ckeys.pkcs12_open(data, text)
    if r is None:
        raise ValueError("Invalid password or PKCS12 data")
    try:
        _der.parse(p7.PFX, data)
    except _der.Bad as e:
        p7.warn("PKCS#12 bundle", e)
    key, cert, cas = r
    return None if key is None else _pkey.private_from_der(key, None), cert and (load_der_x509_certificate(cert[0]), cert[1]), [(load_der_x509_certificate(c), n) for c, n in cas]


def load_key_and_certificates(data, password, backend=None):
    key, cert, cas = _open(data, password)
    return key, cert and cert[0], [c for c, _ in cas]


def load_pkcs12(data, password, backend=None):
    from cryptography.hazmat.primitives.serialization.pkcs12 import PKCS12KeyAndCertificates
    key, cert, cas = _open(data, password)
    return PKCS12KeyAndCertificates(key, cert and PKCS12Certificate(*cert), [PKCS12Certificate(*c) for c in cas])
