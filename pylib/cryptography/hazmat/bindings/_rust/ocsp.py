"""The state of a certificate, asked and answered."""
from cryptography.hazmat.bindings._rust import _der, _names, _pkey, _sign
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import exact, number
from cryptography.hazmat.bindings._rust._der import BITS, ENUM, INT, NULL, OCTETS, OID, SEQ, U8, X509_TIME, Choice, Default, DefinedBy, Explicit, Implicit, Octets, Opt, Record, SequenceOf, Struct
from cryptography.hazmat.bindings._rust._names import CERTIFICATE, EXTENSIONS, GENERAL_NAME, NAME, Kept, aware, date, extensions_in, extensions_out, naive, oid, old_date, signed, unsigned
from cryptography.hazmat.bindings._rust._pkey import ALGORITHM, algorithm
from cryptography.hazmat.bindings._rust._serial import Encoding

_ID = Struct("CertID", hash_algorithm=ALGORITHM, issuer_name_hash=OCTETS, issuer_key_hash=OCTETS, serial_number=INT)
_REQUEST = Struct("OCSPRequest", tbs_request=Struct("TBSRequest", version=Default(Explicit(0, U8), 0), requestor_name=Opt(Explicit(1, GENERAL_NAME)), request_list=SequenceOf(Struct("Request", req_cert=_ID, single_request_extensions=Opt(Explicit(0, EXTENSIONS)))),
                                                    raw_request_extensions=Opt(Explicit(2, EXTENSIONS))), optional_signature=Opt(Explicit(0, SEQ)))
_status = Choice("CertStatus", Good=Implicit(0, NULL), Revoked=Implicit(1, Struct("RevokedInfo", revocation_time=X509_TIME, revocation_reason=Opt(Explicit(0, ENUM)))), Unknown=Implicit(2, NULL))
_single = Struct("SingleResponse", cert_id=_ID, cert_status=_status, this_update=X509_TIME, next_update=Opt(Explicit(0, X509_TIME)), raw_single_extensions=Opt(Explicit(1, EXTENSIONS)))
_DATA = Struct("ResponseData", version=Default(Explicit(0, U8), 0), responder_id=Choice("ResponderId", ByName=Explicit(1, NAME), ByKey=Explicit(2, OCTETS)), produced_at=X509_TIME, responses=SequenceOf(_single), raw_response_extensions=Opt(Explicit(1, EXTENSIONS)))
_basic = Struct("BasicOCSPResponse", tbs_response_data=Kept(_DATA), signature_algorithm=ALGORITHM, signature=BITS, certs=Opt(Explicit(0, SequenceOf(Kept(CERTIFICATE)))))
_RESPONSE = Struct("OCSPResponse", response_status=ENUM, response_bytes=Opt(Explicit(0, Struct("ResponseBytes", response_type=OID, response=DefinedBy("response_type", {o.OCSP_BASIC_OID: Octets(_basic)}, False)))))
_HASHES = {getattr(o, n + "_OID"): n for n in ("SHA1", "SHA224", "SHA256", "SHA384", "SHA512")}


def _hash(name, data):
    from cryptography.hazmat.bindings._rust.x509 import _hashed
    return _hashed(name, data)


def _hash_algorithm(i):
    from cryptography.hazmat.primitives import hashes
    if i.hash_algorithm.oid not in _HASHES:
        raise _sign.unsupported(f"Signature algorithm OID: {i.hash_algorithm.oid} not recognized")
    return getattr(hashes, _HASHES[i.hash_algorithm.oid])()


def _id(h, pair, hashed):
    """What a certificate is called in requests: from it and who made it, or from their hashes."""
    from cryptography.hazmat.bindings._rust.x509 import Certificate
    a = algorithm(getattr(o, h.name.upper() + "_OID"), ())
    if pair is not None:
        cert, issuer = (exact(x, None, Certificate)._c.tbs_cert for x in pair)
        return Record(hash_algorithm=a, issuer_name_hash=_hash(h, NAME.dump(cert.issuer)), issuer_key_hash=_hash(h, issuer.spki.subject_public_key[0]), serial_number=cert.serial)
    name, key, serial = hashed
    return Record(hash_algorithm=a, issuer_name_hash=exact(name, None), issuer_key_hash=exact(key, None), serial_number=unsigned(serial))


def _nonce(i, b):
    from cryptography import x509
    if i != o.NONCE_OID:
        return None
    try:
        b = _der.parse(OCTETS, b)
    except _der.Bad:
        pass
    return x509.OCSPNonce(b)


def _request_extension(i, b):
    if i == o.ACCEPTABLE_RESPONSES_OID:
        from cryptography import x509
        return x509.OCSPAcceptableResponses([oid(x) for x in _der.parse(_names._oids, b)])
    return _nonce(i, b)


def _single_extension(i, b):
    if i == o.SIGNED_CERTIFICATE_TIMESTAMPS_OID:
        from cryptography import x509
        from cryptography.hazmat.bindings._rust.x509 import timestamps
        return x509.SignedCertificateTimestamps(timestamps(_der.parse(OCTETS, b), False))
    return _names.entry_extension(i, b)


def _written(raw, encoding):
    if exact(encoding, "encoding", Encoding) is not Encoding.DER:
        raise ValueError("The only allowed encoding value is Encoding.DER")
    return raw


class OCSPRequest:
    __slots__ = ("_raw", "_c", "_extensions")
    __new__ = _pkey.cannot_make

    def _id(self): return self._c.request_list[0].req_cert

    @property
    def issuer_name_hash(self): return self._id().issuer_name_hash

    @property
    def issuer_key_hash(self): return self._id().issuer_key_hash

    @property
    def hash_algorithm(self): return _hash_algorithm(self._id())

    @property
    def serial_number(self): return signed(self._id().serial_number)

    @property
    def extensions(self):
        if self._extensions is None:
            self._extensions = extensions_in(self._c.raw_request_extensions, _request_extension)
        return self._extensions

    def public_bytes(self, encoding): return _written(self._raw, encoding)


def load_der_ocsp_request(data):
    c = _der.load(_REQUEST, exact(data, "data")).tbs_request
    if c.version != 0:
        raise ValueError(f"{c.version} is not a valid OCSP request version")
    if len(c.request_list) != 1:
        raise NotImplementedError("OCSP request contains more than one request")
    r = object.__new__(OCSPRequest)
    r._raw, r._c, r._extensions = data, c, None
    return r


def create_ocsp_request(builder):
    pair = builder._request
    if pair is not None:
        cert, issuer, h = pair
        i = _id(h, (cert, issuer), None)
    else:
        *hashed, h = builder._request_hash
        i = _id(h, None, hashed)
    return load_der_ocsp_request(_REQUEST.dump(Record(tbs_request=Record(version=0, request_list=[Record(req_cert=i)], raw_request_extensions=extensions_out(builder._extensions)))))


class _Answer:
    """What is said of one certificate: _one() is where it is."""
    __slots__ = ()

    @property
    def serial_number(self): return signed(self._one().cert_id.serial_number)

    @property
    def issuer_key_hash(self): return self._one().cert_id.issuer_key_hash

    @property
    def issuer_name_hash(self): return self._one().cert_id.issuer_name_hash

    @property
    def hash_algorithm(self): return _hash_algorithm(self._one().cert_id)

    @property
    def certificate_status(self):
        from cryptography.x509.ocsp import OCSPCertStatus
        return getattr(OCSPCertStatus, self._one().cert_status[0].upper())

    def _revoked(self, name):
        kind, v = self._one().cert_status
        return getattr(v, name) if kind == "Revoked" else None

    @property
    def revocation_time(self):
        old_date("revocation_time", 43)
        return _names._optional(naive, self._revoked("revocation_time"))

    @property
    def revocation_time_utc(self): return _names._optional(aware, self._revoked("revocation_time"))

    @property
    def revocation_reason(self): return _names._optional(_names.reason, self._revoked("revocation_reason"))

    @property
    def this_update(self):
        old_date(self._this_update, 43)
        return naive(self._one().this_update)

    @property
    def this_update_utc(self): return aware(self._one().this_update)

    @property
    def next_update(self):
        old_date("next_update", 43)
        return _names._optional(naive, self._one().next_update)

    @property
    def next_update_utc(self): return _names._optional(aware, self._one().next_update)


class OCSPSingleResponse(_Answer):
    __slots__ = ("_c",)
    __new__ = _pkey.cannot_make
    _this_update = "revocation_time"          # so it says

    def _one(self): return self._c


class OCSPResponseIterator:
    __slots__ = ("_left",)
    __new__ = _pkey.cannot_make

    def __iter__(self): return self

    def __next__(self):
        if not self._left:
            raise StopIteration
        r = object.__new__(OCSPSingleResponse)
        r._c = self._left.pop()
        return r


_STATUSES = {0: "SUCCESSFUL", 1: "MALFORMED_REQUEST", 2: "INTERNAL_ERROR", 3: "TRY_LATER", 5: "SIG_REQUIRED", 6: "UNAUTHORIZED"}


class OCSPResponse(_Answer):
    __slots__ = ("_raw", "_status", "_c", "_extensions", "_single")
    __new__ = _pkey.cannot_make
    _this_update = "this_update"

    def _good(self):
        if self._c is None:
            raise ValueError("OCSP response status is not successful so the property has no value")
        return self._c

    def _data(self): return self._good().tbs_response_data

    def _one(self):
        r = self._data().responses
        if len(r) != 1:
            raise ValueError(f"OCSP response contains {len(r)} SINGLERESP structures.  Use .response_iter to iterate through them")
        return r[0]

    @property
    def responses(self):
        r = object.__new__(OCSPResponseIterator)
        r._left = self._data().responses[::-1]
        return r

    @property
    def response_status(self):
        from cryptography.x509.ocsp import OCSPResponseStatus
        return getattr(OCSPResponseStatus, _STATUSES[self._status])

    @property
    def responder_name(self):
        kind, v = self._data().responder_id
        return _names.reading(_names.name_in)(v) if kind == "ByName" else None

    @property
    def responder_key_hash(self):
        kind, v = self._data().responder_id
        return v if kind == "ByKey" else None

    @property
    def produced_at(self):
        old_date("produced_at", 43)
        return naive(self._data().produced_at)

    @property
    def produced_at_utc(self): return aware(self._data().produced_at)

    @property
    def signature_algorithm_oid(self): return oid(self._good().signature_algorithm.oid)

    @property
    def signature_hash_algorithm(self): return _sign.listed_hash(self._good().signature_algorithm)

    @property
    def signature(self): return self._good().signature[0]

    @property
    def tbs_response_bytes(self): return self._data().raw

    @property
    def certificates(self):
        from cryptography.hazmat.bindings._rust.x509 import Certificate
        return [Certificate._new(c.raw, c) for c in self._good().certs or ()]

    @property
    def extensions(self):
        if self._extensions is None:
            self._extensions = extensions_in(self._data().raw_response_extensions, _nonce)
        return self._extensions

    @property
    def single_extensions(self):
        if self._single is None:
            self._single = extensions_in(self._one().raw_single_extensions, _single_extension)
        return self._single

    def public_bytes(self, encoding): return _written(self._raw, encoding)


def load_der_ocsp_response(data):
    c = _der.load(_RESPONSE, exact(data, "data"))
    b = c.response_bytes
    if c.response_status not in _STATUSES:
        raise ValueError("OCSP response has an unknown status code")
    if c.response_status == 0 and b is None:
        raise ValueError("Successful OCSP response does not contain a BasicResponse")
    if c.response_status != 0 and b is not None:
        raise ValueError("Unsuccessful OCSP response contains a BasicResponse")
    if b is not None and b.response.tbs_response_data.version != 0:
        raise ValueError(f"{b.response.tbs_response_data.version} is not a valid OCSP response version")
    r = object.__new__(OCSPResponse)
    r._raw, r._status, r._c, r._extensions, r._single = data, c.response_status, None if b is None else b.response, None, None
    return r


def _state(s):
    from cryptography.x509.extensions import _CRL_ENTRY_REASON_ENUM_TO_CODE
    from cryptography.x509.ocsp import OCSPCertStatus
    if s._cert_status is OCSPCertStatus.GOOD:
        return "Good", ()
    if s._cert_status is OCSPCertStatus.UNKNOWN:
        return "Unknown", ()
    reason = None if s._revocation_reason is None else _CRL_ENTRY_REASON_ENUM_TO_CODE[s._revocation_reason]
    return "Revoked", Record(revocation_time=date(s._revocation_time), revocation_reason=reason)


def create_ocsp_response(status, builder, private_key, hash_algorithm):
    import datetime
    from cryptography.hazmat.bindings._rust.x509 import Certificate
    from cryptography.hazmat.primitives.hashes import SHA1
    from cryptography.x509.ocsp import OCSPResponderEncoding
    n = number(status.value, None, 32)
    if n:
        return load_der_ocsp_response(_RESPONSE.dump(Record(response_status=n, response_bytes=None)))
    s = builder._response
    responder, encoding = builder._responder_id
    subject = exact(responder, None, Certificate)._c.tbs_cert
    state = _state(s)
    updates = _names._optional(date, s._next_update), date(s._this_update)
    one = Record(cert_id=_id(s._algorithm, s._resp, s._resp_hash), cert_status=state, this_update=updates[1], next_update=updates[0], raw_single_extensions=None)
    who = ("ByKey", _hash(SHA1(), subject.spki.subject_public_key[0])) if encoding is OCSPResponderEncoding.HASH else ("ByName", subject.subject)
    data = Record(version=0, responder_id=who, produced_at=date(datetime.datetime.now(datetime.timezone.utc)), responses=[one], raw_response_extensions=extensions_out(builder._extensions))
    a = _sign.signature_algorithm(private_key, hash_algorithm, None)
    signature = _sign.sign(private_key, hash_algorithm, None, None, _DATA.dump(data))
    if responder.public_key() != private_key.public_key():
        raise ValueError("Certificate public key and provided private key do not match")
    certs = None if builder._certs is None else [exact(c, None, Certificate)._c for c in builder._certs]
    basic = Record(tbs_response_data=data, signature_algorithm=a, signature=(signature, 0), certs=certs)
    return load_der_ocsp_response(_RESPONSE.dump(Record(response_status=0, response_bytes=Record(response_type=o.OCSP_BASIC_OID, response=basic))))
