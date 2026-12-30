import datetime

from cryptography.hazmat.bindings._rust import _der, _names, _pem, _pkey, _sign
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import exact
from cryptography.hazmat.bindings._rust._der import BITS, Explicit, Implicit, Opt, Record, SequenceOf, SetOf, Struct, Tlv, U8
from cryptography.hazmat.bindings._rust._names import CERTIFICATE, EXTENSIONS, NAME, TIME, Kept, aware, extensions_in, extensions_out, name_in, name_out, naive, not_positive, oid, oid_of, old_date, reading, signed, time, unsigned
from cryptography.hazmat.bindings._rust._pkey import ALGORITHM, ATTRIBUTE, SPKI, algorithm
from cryptography.hazmat.bindings._rust._serial import Encoding, PublicFormat
from cryptography.hazmat.bindings._rust._verify import ClientVerifier, Criticality, ExtensionPolicy, Policy, PolicyBuilder, ServerVerifier, Store, VerificationError, VerifiedClient

_REQUEST = Struct("Csr", csr_info=Kept(Struct("CertificationRequestInfo", version=U8, subject=NAME, spki=Kept(SPKI), attributes=Implicit(0, SetOf(ATTRIBUTE)))), signature_alg=ALGORITHM, signature=BITS)
_REVOKED = Struct("RevokedCertificate", user_certificate=_der.INT, revocation_date=TIME, raw_crl_entry_extensions=Opt(EXTENSIONS))
_LIST = Struct("CertificateRevocationList", tbs_cert_list=Kept(Struct("TBSCertList", version=Opt(U8), signature=ALGORITHM, issuer=NAME, this_update=TIME, next_update=Opt(TIME), revoked_certificates=Opt(SequenceOf(_REVOKED)), raw_crl_extensions=Opt(Explicit(0, EXTENSIONS)))),
               signature_algorithm=ALGORITHM, signature_value=BITS)


class _Signed:
    """What certificates, requests and lists have in common: the bytes, what was read in them, and what has been asked already."""
    __slots__ = ("_raw", "_c", "_seen")
    __new__ = _pkey.cannot_make

    @classmethod
    def _new(cls, raw, c):
        r = object.__new__(cls)
        r._raw, r._c, r._seen = raw, c, {}
        return r

    def _once(self, name, f, *a):
        if name not in self._seen:
            self._seen[name] = f(*a)
        return self._seen[name]

    @property
    def signature_algorithm_oid(self): return oid(self._algorithm().oid)

    @property
    def signature_hash_algorithm(self): return _sign.hash_of(self._algorithm())

    @property
    def signature_algorithm_parameters(self): return _sign.parameters_of(self._algorithm())

    def __eq__(self, other): return self._raw == other._raw if type(other) is type(self) else NotImplemented

    __hash__ = None


def _hashed(algorithm, data):
    from cryptography.hazmat.bindings._rust.openssl.hashes import Hash
    h = Hash(algorithm)
    h.update(data)
    return h.finalize()


def _written(tag, raw, encoding): return _pem.encoded(tag, raw, exact(encoding, "encoding", Encoding))


def _bad_version(what, v):
    from cryptography.x509 import InvalidVersion
    return InvalidVersion(f"{v} is not a valid {what} version", v)


# Certificates
@reading
def _name_at(names, field):
    try:
        return name_in(names)
    except _der.Bad as e:
        raise e.at(field)


def _certificate_extension(i, b):
    from cryptography import x509
    if i == o.PRECERT_POISON_OID:
        _der.parse(_der.NULL, b)
        return x509.PrecertPoison()
    if i == o.PRECERT_SIGNED_CERTIFICATE_TIMESTAMPS_OID:
        return x509.PrecertificateSignedCertificateTimestamps(timestamps(_der.parse(_der.OCTETS, b), True))
    return _names.certificate_extension(i, b)


class Certificate(_Signed):
    __slots__ = ()

    def _algorithm(self): return self._c.signature_alg

    def __hash__(self): return hash(self._raw)

    def __repr__(self): return f"<Certificate(subject={self.subject!r}, ...)>"

    def __deepcopy__(self, memo): return self

    def public_key(self): return self._once("key", _pkey.public_from_der, self._c.tbs_cert.spki.raw)

    @property
    def public_key_algorithm_oid(self): return oid(self._c.tbs_cert.spki.algorithm.oid)

    def fingerprint(self, algorithm): return _hashed(algorithm, self._raw)

    def public_bytes(self, encoding): return _written("CERTIFICATE", self._raw, encoding)

    @property
    def serial_number(self):
        n = self._c.tbs_cert.serial
        not_positive(n)
        return signed(n)

    @property
    def version(self): return _version(self._c.tbs_cert.version)

    @property
    def issuer(self): return self._once("issuer", _name_at, self._c.tbs_cert.issuer, "issuer")

    @property
    def subject(self): return self._once("subject", _name_at, self._c.tbs_cert.subject, "subject")

    @property
    def tbs_certificate_bytes(self): return self._c.tbs_cert.raw

    @property
    def tbs_precertificate_bytes(self):
        t = self._c.tbs_cert
        every = t.raw_extensions or []
        _names.repeated(every)
        left = [x for x in every if x.extn_id != o.PRECERT_SIGNED_CERTIFICATE_TIMESTAMPS_OID]
        if len(left) == len(every):
            raise ValueError("Could not find pre-certificate SCT list extension")
        r = Record(**vars(t))
        r.raw_extensions = left
        return dict(CERTIFICATE.fields)["tbs_cert"].dump(r)

    @property
    def signature(self): return self._c.signature[0]

    @property
    def not_valid_before(self):
        old_date("not_valid_before")
        return naive(self._c.tbs_cert.validity.not_before[1])

    @property
    def not_valid_before_utc(self): return aware(self._c.tbs_cert.validity.not_before[1])

    @property
    def not_valid_after(self):
        old_date("not_valid_after")
        return naive(self._c.tbs_cert.validity.not_after[1])

    @property
    def not_valid_after_utc(self): return aware(self._c.tbs_cert.validity.not_after[1])

    @property
    def extensions(self): return self._once("extensions", extensions_in, self._c.tbs_cert.raw_extensions, _certificate_extension)

    def verify_directly_issued_by(self, issuer):
        exact(issuer, "issuer", Certificate)
        t = self._c.tbs_cert
        if t.signature_alg != self._c.signature_alg:
            raise ValueError("Inner and outer signature algorithms do not match. This is an invalid certificate.")
        if t.issuer != issuer._c.tbs_cert.subject:
            raise ValueError("Issuer certificate subject does not match certificate issuer.")
        _signed_by(self, _pkey.public_from_der(issuer._c.tbs_cert.spki.raw))


def _signed_by(cert, key): _sign.verify(key, cert._c.signature_alg, cert._c.signature[0], cert._c.tbs_cert.raw)


def _version(v):
    from cryptography.x509 import Version
    if v != 0 and v != 2:
        raise _bad_version("X509", v)
    return Version.v3 if v else Version.v1


def load_der_x509_certificate(data, backend=None):
    c = _der.load(CERTIFICATE, exact(data, "data"))
    _version(c.tbs_cert.version)
    not_positive(c.tbs_cert.serial)
    return Certificate._new(data, c)


_CERTIFICATES = "CERTIFICATE", "X509 CERTIFICATE"


def load_pem_x509_certificate(data, backend=None):
    return load_der_x509_certificate(_pem.find(exact(data, "data"), _CERTIFICATES, "Valid PEM but no BEGIN CERTIFICATE/END CERTIFICATE delimiters. Are you sure this is a certificate?").data)


def load_pem_x509_certificates(data):
    r = [load_der_x509_certificate(p.data) for p in _pem.parse_many(exact(data, "data")) if p.tag in _CERTIFICATES]
    if not r:
        raise _pem._bad("MalformedFraming")
    return r


def _spki(key): return _der.load(SPKI, exact(key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo), None))


def create_x509_certificate(builder, private_key, hash_algorithm, rsa_padding, ecdsa_deterministic):
    a = algorithm(o.UNSIGNED_OID) if private_key is None else _sign.signature_algorithm(private_key, hash_algorithm, rsa_padding)
    spki = _spki(builder._public_key)
    if builder._public_key_rsa_padding is not None:
        spki.algorithm = algorithm(o.RSASSA_PSS_OID)
    serial = unsigned(builder._serial_number)
    t = Record(version=builder._version.value, serial=serial, signature_alg=a, issuer=name_out(builder._issuer_name), validity=Record(not_before=time(builder._not_valid_before), not_after=time(builder._not_valid_after)), subject=name_out(builder._subject_name), spki=spki,
               issuer_unique_id=None, subject_unique_id=None, raw_extensions=extensions_out(builder._extensions))
    s = b"" if private_key is None else _sign.sign(private_key, hash_algorithm, rsa_padding, ecdsa_deterministic, dict(CERTIFICATE.fields)["tbs_cert"].dump(t))
    return load_der_x509_certificate(CERTIFICATE.dump(Record(tbs_cert=t, signature_alg=a, signature=(s, 0))))


# Requests
class CertificateSigningRequest(_Signed):
    __slots__ = ()

    def _algorithm(self): return self._c.signature_alg

    def __hash__(self): return hash(self._raw)

    def public_key(self): return _pkey.public_from_der(self._c.csr_info.spki.raw)

    @property
    def public_key_algorithm_oid(self): return oid(self._c.csr_info.spki.algorithm.oid)

    @property
    def subject(self): return reading(name_in)(self._c.csr_info.subject)

    @property
    def tbs_certrequest_bytes(self): return self._c.csr_info.raw

    @property
    def signature(self): return self._c.signature[0]

    def public_bytes(self, encoding): return _written("CERTIFICATE REQUEST", self._raw, encoding)

    @property
    def attributes(self): return self._once("attributes", self._attributes)

    def _attributes(self):
        from cryptography import x509
        r = []
        for a in self._c.csr_info.attributes:
            if len(a.values) != 1:
                raise ValueError("Only single-valued attributes are supported")
            v = a.values[0]
            if v.tag > 255:
                raise ValueError("Long-form tags are not supported in CSR attribute values")
            r.append(x509.Attribute(oid(a.type_id), v.data, v.tag))
        return x509.Attributes(r)

    @property
    def extensions(self):
        raw = None
        for a in self._c.csr_info.attributes:
            if a.type_id == o.EXTENSION_REQUEST_OID or a.type_id == o.MS_EXTENSION_REQUEST:
                try:
                    if raw is not None or len(a.values) != 1:
                        raise _der.invalid()
                    raw = _der.parse(EXTENSIONS, a.values[0].full)
                except _der.Bad:
                    raise ValueError("Only single-valued attributes are supported") from None
        return self._once("extensions", extensions_in, raw, _names.certificate_extension)

    @property
    def is_signature_valid(self): return _valid(self.public_key(), self._c.signature_alg, self._c.signature[0], self._c.csr_info.raw)


def _valid(key, a, signature, data):
    try:
        _sign.verify(key, a, signature, data)
        return True
    except Exception:
        return False


def load_der_x509_csr(data, backend=None):
    c = _der.load(_REQUEST, exact(data, "data"))
    if c.csr_info.version != 0:
        raise _bad_version("CSR", c.csr_info.version)
    return CertificateSigningRequest._new(data, c)


def load_pem_x509_csr(data, backend=None):
    return load_der_x509_csr(_pem.find(exact(data, "data"), ("CERTIFICATE REQUEST", "NEW CERTIFICATE REQUEST"), "Valid PEM but no BEGIN CERTIFICATE REQUEST/END CERTIFICATE REQUEST delimiters. Are you sure this is a CSR?").data)


def create_x509_csr(builder, private_key, hash_algorithm, rsa_padding, ecdsa_deterministic):
    a = _sign.signature_algorithm(private_key, hash_algorithm, rsa_padding)
    spki = _spki(private_key.public_key())
    attributes = []
    if (e := extensions_out(builder._extensions)) is not None:
        attributes.append(Record(type_id=o.EXTENSION_REQUEST_OID, values=[_der.parse(_der.TLV, EXTENSIONS.dump(e))]))
    for i, v, tag in builder._attributes:
        i, v = oid_of(i), exact(v, None)
        if tag is None:
            tag = 12
            try:
                v.decode()
            except UnicodeDecodeError:
                raise ValueError("Attribute values must be valid utf-8.") from None
        attributes.append(Record(type_id=i, values=[Tlv.Value(tag, v)]))
    c = Record(version=0, subject=name_out(builder._subject_name), spki=spki, attributes=attributes)
    s = _sign.sign(private_key, hash_algorithm, rsa_padding, ecdsa_deterministic, dict(_REQUEST.fields)["csr_info"].dump(c))
    return load_der_x509_csr(_REQUEST.dump(Record(csr_info=c, signature_alg=a, signature=(s, 0))))


# Lists of revoked certificates
class RevokedCertificate:
    __slots__ = ("_c", "_extensions")
    __new__ = _pkey.cannot_make

    @classmethod
    def _new(cls, c):
        r = object.__new__(cls)
        r._c, r._extensions = c, None
        return r

    @property
    def serial_number(self): return signed(self._c.user_certificate)

    @property
    def revocation_date(self):
        old_date("revocation_date")
        return naive(self._c.revocation_date[1])

    @property
    def revocation_date_utc(self): return aware(self._c.revocation_date[1])

    @property
    def extensions(self):
        if self._extensions is None:
            self._extensions = extensions_in(self._c.raw_crl_entry_extensions, _names.entry_extension)
        return self._extensions


class CRLIterator:
    __slots__ = ("_left",)
    __new__ = _pkey.cannot_make

    def __len__(self): return len(self._left)

    def __iter__(self): return self

    def __next__(self):
        if not self._left:
            raise StopIteration
        return RevokedCertificate._new(self._left.pop())


class CertificateRevocationList(_Signed):
    __slots__ = ()

    def _algorithm(self): return self._c.signature_algorithm

    def _all(self): return self._c.tbs_cert_list.revoked_certificates or []

    def __len__(self): return len(self._all())

    def __iter__(self):
        r = object.__new__(CRLIterator)
        r._left = self._all()[::-1]
        return r

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return [RevokedCertificate._new(c) for c in self._all()[idx]]
        if not hasattr(type(idx), "__index__"):
            raise TypeError(f"'{type(idx).__name__}' object cannot be interpreted as an integer")
        n = idx.__index__()
        if not -len(self) <= n < len(self):
            raise IndexError
        return RevokedCertificate._new(self._all()[n])

    def fingerprint(self, algorithm): return _hashed(algorithm, self._raw)

    def public_bytes(self, encoding): return _written("X509 CRL", self._raw, encoding)

    @property
    def signature(self): return self._c.signature_value[0]

    @property
    def tbs_certlist_bytes(self): return self._c.tbs_cert_list.raw

    @property
    def issuer(self): return reading(name_in)(self._c.tbs_cert_list.issuer)

    @property
    def next_update(self):
        old_date("next_update")
        t = self._c.tbs_cert_list.next_update
        return None if t is None else naive(t[1])

    @property
    def next_update_utc(self):
        t = self._c.tbs_cert_list.next_update
        return None if t is None else aware(t[1])

    @property
    def last_update(self):
        old_date("last_update")
        return naive(self._c.tbs_cert_list.this_update[1])

    @property
    def last_update_utc(self): return aware(self._c.tbs_cert_list.this_update[1])

    @property
    def extensions(self): return self._once("extensions", extensions_in, self._c.tbs_cert_list.raw_crl_extensions, _names.list_extension)

    def get_revoked_certificate_by_serial_number(self, serial_number):
        n = unsigned(exact(serial_number, "serial", int))
        return next((RevokedCertificate._new(c) for c in self._all() if c.user_certificate == n), None)

    def is_signature_valid(self, public_key):
        _sign.kind(public_key, False)
        return _valid(public_key, self._c.signature_algorithm, self._c.signature_value[0], self._c.tbs_cert_list.raw)


def load_der_x509_crl(data, backend=None):
    c = _der.load(_LIST, exact(data, "data"))
    v = c.tbs_cert_list.version
    if v is not None and v != 1:
        raise _bad_version("CRL", v)
    if c.tbs_cert_list.signature != c.signature_algorithm:
        raise ValueError("Inner and outer signature algorithms do not match. This is an invalid CRL.")
    return CertificateRevocationList._new(data, c)


def load_pem_x509_crl(data, backend=None): return load_der_x509_crl(_pem.find(exact(data, "data"), ("X509 CRL",), "Valid PEM but no BEGIN X509 CRL/END X509 delimiters. Are you sure this is a CRL?").data)


def create_revoked_certificate(builder):
    c = Record(user_certificate=unsigned(builder._serial_number), revocation_date=time(builder._revocation_date), raw_crl_entry_extensions=extensions_out(builder._extensions))
    return RevokedCertificate._new(_der.load(_REVOKED, _REVOKED.dump(c)))


def create_x509_crl(builder, private_key, hash_algorithm, rsa_padding, ecdsa_deterministic):
    a = _sign.signature_algorithm(private_key, hash_algorithm, rsa_padding)
    revoked = [exact(c, None, RevokedCertificate)._c for c in builder._revoked_certificates]
    t = Record(version=1, signature=a, issuer=name_out(builder._issuer_name), this_update=time(builder._last_update), next_update=time(builder._next_update), revoked_certificates=revoked or None, raw_crl_extensions=extensions_out(builder._extensions))
    s = _sign.sign(private_key, hash_algorithm, rsa_padding, ecdsa_deterministic, dict(_LIST.fields)["tbs_cert_list"].dump(t))
    return load_der_x509_crl(_LIST.dump(Record(tbs_cert_list=t, signature_algorithm=a, signature_value=(s, 0))))


# Timestamps of certificate transparency
_SCT_HASHES, _SCT_KEYS = {1: "MD5", 2: "SHA1", 3: "SHA224", 4: "SHA256", 5: "SHA384", 6: "SHA512"}, {1: "RSA", 2: "DSA", 3: "ECDSA"}


class Sct:
    __slots__ = ("_data", "_f", "_pre")
    __new__ = _pkey.cannot_make

    def __eq__(self, other): return self._data == other._data if type(other) is Sct else NotImplemented

    def __hash__(self): return hash(self._data)

    @property
    def version(self):
        from cryptography.x509.certificate_transparency import Version
        return Version.v1

    @property
    def log_id(self): return self._f[0]

    @property
    def timestamp(self):
        t = self._f[1]
        return datetime.datetime.fromtimestamp(t // 1000, datetime.timezone.utc).replace(microsecond=t % 1000 * 1000, tzinfo=None)

    @property
    def entry_type(self):
        from cryptography.x509.certificate_transparency import LogEntryType
        return LogEntryType.PRE_CERTIFICATE if self._pre else LogEntryType.X509_CERTIFICATE

    @property
    def signature_hash_algorithm(self):
        from cryptography.hazmat.primitives import hashes
        return getattr(hashes, _SCT_HASHES[self._f[3]])()

    @property
    def signature_algorithm(self):
        from cryptography.x509.certificate_transparency import SignatureAlgorithm
        return getattr(SignatureAlgorithm, _SCT_KEYS[self._f[4]])

    @property
    def signature(self): return self._f[5]

    @property
    def extension_bytes(self): return self._f[2]


class _Reader:
    def __init__(self, data): self.data = data

    def take(self, n):
        if n > len(self.data):
            raise ValueError("Invalid SCT length")
        r, self.data = self.data[:n], self.data[n:]
        return r

    def prefixed(self): return self.take(int.from_bytes(self.take(2), "big"))


def timestamps(data, pre):
    outer = _Reader(data)
    every = _Reader(outer.prefixed())
    if outer.data:
        raise ValueError("Invalid SCT length")
    r = []
    while every.data:
        raw = every.prefixed()
        s = _Reader(raw)
        if s.take(1) != b"\0":
            raise ValueError("Invalid SCT version")
        log, t, more = s.take(32), int.from_bytes(s.take(8), "big"), s.prefixed()
        h = s.take(1)[0]
        if h not in _SCT_HASHES:
            raise ValueError(f"Invalid/unsupported hash algorithm for SCT: {h}")
        k = s.take(1)[0]
        if k not in _SCT_KEYS:
            raise ValueError(f"Invalid/unsupported signature algorithm for SCT: {k}")
        signature = s.prefixed()
        if s.data:
            raise ValueError("Invalid SCT length")
        x = object.__new__(Sct)
        x._data, x._f, x._pre = raw, (log, t, more, h, k, signature), pre
        r.append(x)
    return r


# Pieces
def encode_name_bytes(name): return NAME.dump(name_out(name))


def parse_name_bytes(data): return reading(name_in)(_der.load(NAME, exact(data, "data")))


def encode_extension_value(extension):
    i = oid_of(extension.oid)
    r = _names.extension_out(i, extension)
    if r is None:
        raise NotImplementedError(f"Extension not supported: {i}")
    return r
