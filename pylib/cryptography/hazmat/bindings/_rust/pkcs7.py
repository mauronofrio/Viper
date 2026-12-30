"""PKCS #7 (S/MIME): signed and encrypted messages, lists of certificates."""
import _ckeys
import _crypt
from cryptography.hazmat.bindings._rust import _der, _names, _pem, _sign
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust import _pkcs7 as p7
from cryptography.hazmat.bindings._rust._args import buf, exact, unsupported
from cryptography.hazmat.bindings._rust._der import OCTETS, OID, SEQUENCE, Record, wrap
from cryptography.hazmat.bindings._rust._pkey import algorithm
from cryptography.hazmat.bindings._rust._serial import Encoding
from cryptography.hazmat.bindings._rust.x509 import Certificate, _hashed, load_der_x509_certificate

_TYPE, _DIGEST, _TIME, _CAPABILITIES = ("1.2.840.113549.1.9." + x for x in ("3", "4", "5", "15"))


def _options(options):
    from cryptography.hazmat.primitives.serialization.pkcs7 import PKCS7Options
    return exact(options, "options", list), PKCS7Options


def _canonical(data, text):
    """The data with the ends of lines of mail, with the header of text and without."""
    data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return (b"Content-Type: text/plain\r\n\r\n" if text else b"") + data, data


def _write(kind, value, encoding): return _pem.encoded("PKCS7", p7.CONTENT.dump(p7.content(kind, value)), encoding)


def _signed(certs, digests=(), content=None, signers=()):
    return Record(version=1, digest_algorithms=digests, content_info=p7.content(p7.DATA, content), certificates=certs, signer_infos=signers)


def _serial(cert): return Record(issuer=cert._c.tbs_cert.issuer, serial_number=cert._c.tbs_cert.serial)


def serialize_certificates(py_certs, encoding):
    certs = [exact(c, "py_certs", Certificate) for c in py_certs]
    exact(encoding, "encoding", Encoding)
    if not certs:
        raise TypeError("certs must be a list of certs with length >= 1")
    return _write(p7.SIGNED, _signed([c._raw for c in certs]), encoding)


def encrypt_and_serialize(builder, content_encryption_algorithm, encoding, options):
    from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
    from cryptography.hazmat.primitives.ciphers.algorithms import AES128
    options, O = _options(options)
    exact(encoding, "encoding", Encoding)
    data = buf(builder._data, None)
    if O.Binary not in options:
        data = _canonical(data, O.Text in options)[0]
    small = content_encryption_algorithm == AES128
    key, iv = _crypt.random(content_encryption_algorithm.key_size // 8), _crypt.random(16)
    data = _crypt.whole("AES-128-CBC" if small else "AES-256-CBC", True, key, iv, data)
    if data is None:
        _crypt.fail()
    people = [Record(version=0, issuer_and_serial_number=_serial(c), key_encryption_algorithm=algorithm(o.RSA_OID, ()), encrypted_key=c.public_key().encrypt(key, PKCS1v15())) for c in builder._recipients]
    v = Record(version=0, recipient_infos=people, encrypted_content_info=Record(content_type=p7.DATA, content_encryption_algorithm=algorithm(o.AES_128_CBC_OID if small else o.AES_256_CBC_OID, iv), encrypted_content=data))
    if encoding is Encoding.SMIME:
        from cryptography.hazmat.primitives.serialization.pkcs7 import _smime_enveloped_encode
        return _smime_enveloped_encode(_write(p7.ENVELOPED, v, Encoding.DER))
    return _write(p7.ENVELOPED, v, encoding)


def decrypt_smime(data, certificate, private_key, options):
    from cryptography.hazmat.primitives.serialization.pkcs7 import _smime_enveloped_decode
    data = buf(data)
    exact(certificate, "certificate", Certificate)
    exact(options, "options", list)
    return decrypt_der(_smime_enveloped_decode(data), certificate, private_key, options)


def decrypt_pem(data, certificate, private_key, options):
    exact(data, "data")
    exact(certificate, "certificate", Certificate)
    exact(options, "options", list)
    try:
        data.decode()
    except UnicodeDecodeError:
        raise ValueError("Invalid PEM data") from None
    try:
        p = _pem.parse(data)
    except ValueError:
        raise ValueError("Failed to parse PEM data") from None
    if p.tag != "PKCS7":
        raise ValueError("The provided PEM data does not have the PKCS7 tag.")
    return decrypt_der(p.data, certificate, private_key, options)


def _can_decrypt(certificate, private_key, options, O):
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
    for x in options:
        if not isinstance(x, O):
            raise ValueError("options must be from the PKCS7Options enum")
    for x in options:
        if x != O.Text:
            raise ValueError("Only the following options are supported for decryption: Text")
    if not isinstance(certificate.public_key(), RSAPublicKey):
        raise TypeError("Only certificate with RSA public keys are supported at this time.")
    if not isinstance(private_key, RSAPrivateKey):
        raise TypeError("Only RSA private keys are supported at this time.")


def decrypt_der(data, certificate, private_key, options):
    from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7
    exact(data, "data")
    exact(certificate, "certificate", Certificate)
    options, O = _options(options)
    _can_decrypt(certificate, private_key, options, O)
    c = _der.load(p7.CONTENT, data)
    if c._content_type != p7.ENVELOPED:
        raise ValueError("The PKCS7 data is not an EnvelopedData structure.")
    v, me = c.content, _serial(certificate)
    person = next((x for x in v.recipient_infos if x.issuer_and_serial_number == me), None)
    if person is None:
        raise ValueError("No recipient found that matches the given certificate.")
    a = v.encrypted_content_info.content_encryption_algorithm
    if a.oid != o.AES_128_CBC_OID and a.oid != o.AES_256_CBC_OID:
        raise unsupported("Only AES (with key sizes 128 or 256) with CBC mode is currently supported for content decryption.", "UNSUPPORTED_SERIALIZATION")
    if person.key_encryption_algorithm.oid != o.RSA_OID:
        raise unsupported("Only RSA with PKCS #1 v1.5 padding is currently supported for key decryption.", "UNSUPPORTED_SERIALIZATION")
    cls, size = (algorithms.AES128, 16) if a.oid == o.AES_128_CBC_OID else (algorithms.AES256, 32)
    other = _crypt.random(size)                 # what is wrong with the key must not be told (Bleichenbacher)
    try:
        key = exact(private_key.decrypt(person.encrypted_key, PKCS1v15()), None)
    except ValueError:
        key = other
    if len(key) != size:
        key = other
    data = v.encrypted_content_info.encrypted_content
    if data is None:
        raise ValueError("The EnvelopedData structure does not contain encrypted content.")
    d, u = Cipher(cls(key), modes.CBC(a.params)).decryptor(), PKCS7(128).unpadder()
    data = d.update(data) + d.finalize()
    data = u.update(data) + u.finalize()
    if O.Text in options:
        from cryptography.hazmat.primitives.serialization.pkcs7 import _smime_remove_text_headers
        return _smime_remove_text_headers(data)
    return data


def _attribute(kind, value): return Record(type_id=kind, values=[_der.parse(_der.TLV, value)])


def sign_and_serialize(builder, encoding, options):
    import datetime

    from cryptography.hazmat.primitives.asymmetric.padding import PSS
    options, O = _options(options)
    exact(encoding, "encoding", Encoding)
    data, text = buf(builder._data, None), O.Text in options
    full, plain = (data, data) if O.Binary in options else _canonical(data, text)
    now = _names.TIME.dump(_names.time(datetime.datetime.now(datetime.timezone.utc)))
    can = wrap(SEQUENCE, b"".join([wrap(SEQUENCE, OID.dump(x)) for x in (o.AES_256_CBC_OID, o.AES_192_CBC_OID, o.AES_128_CBC_OID)]))
    certs, digests, signers = [exact(c, None, Certificate)._raw for c in builder._additional_certs], [], []
    for cert, key, h, padding in builder._signers:
        attributes, message = None, full
        if O.NoAttributes not in options:
            attributes = [_attribute(_TYPE, OID.dump(p7.DATA)), _attribute(_TIME, now), _attribute(_DIGEST, OCTETS.dump(_hashed(h, full)))]
            if O.NoCapabilities not in options:
                attributes.append(_attribute(_CAPABILITIES, can))
            message = p7.ATTRIBUTES.dump(attributes)
        signature = _sign.sign(key, h, padding, None, message)
        digest = algorithm(getattr(o, h.name.upper() + "_OID"), ())
        if digest not in digests:
            digests.append(digest)
        certs.append(cert._raw)
        how = algorithm(o.RSA_OID, ()) if _sign.kind(key, True) == "rsa" and not isinstance(padding, PSS) else _sign.signature_algorithm(key, h, padding)
        signers.append(Record(version=1, issuer_and_serial_number=_serial(cert), digest_algorithm=digest, authenticated_attributes=attributes, digest_encryption_algorithm=how, encrypted_digest=signature))
    v = _signed(None if O.NoCerts in options else certs, digests, None if O.DetachedSignature in options else full, signers)
    if encoding is Encoding.SMIME:
        from cryptography.hazmat.primitives.serialization.pkcs7 import _smime_signed_encode
        return _smime_signed_encode(plain, _write(p7.SIGNED, v, Encoding.DER), ",".join([_mic[x.oid] for x in digests]), text)
    return _write(p7.SIGNED, v, encoding)


_mic = {getattr(o, f"SHA{n}_OID"): f"sha-{n}" for n in (224, 256, 384, 512)}


def load_pem_pkcs7_certificates(data):
    p = _pem.parse(exact(data, "data"))
    if p.tag != "PKCS7":
        raise ValueError("The provided PEM data does not have the PKCS7 tag.")
    return load_der_pkcs7_certificates(p.data)


def load_der_pkcs7_certificates(data):
    r = _ckeys.pkcs7_certificates(exact(data, "data"))
    if r is None:
        raise ValueError("Unable to parse PKCS7 data")
    kind, certs = r
    if kind != 22:
        raise unsupported(f"Only basic signed structures are currently supported. NID for this data was {kind or 'empty'}", "UNSUPPORTED_SERIALIZATION")
    if certs is None:
        raise ValueError("The provided PKCS7 has no certificate data, but a cert loading method was called.")
    certs = [load_der_x509_certificate(c) for c in certs]
    try:
        _der.load(p7.CONTENT, data)
    except ValueError as e:
        p7.warn("PKCS#7 certificates", f"ValueError: {e}")
    return certs
