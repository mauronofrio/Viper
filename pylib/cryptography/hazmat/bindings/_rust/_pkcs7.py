"""The structures of PKCS #7 and #12."""
from cryptography.hazmat.bindings._rust._der import BMP, INT, OCTETS, OID, SEQ, TLV, U8, U64, Default, DefinedBy, Explicit, Implicit, Octets, Opt, Record, SequenceOf, SetOf, Struct
from cryptography.hazmat.bindings._rust._names import CERTIFICATE, NAME, Kept
from cryptography.hazmat.bindings._rust._pkey import ALGORITHM, ATTRIBUTE, ENCRYPTED

DATA, SIGNED, ENVELOPED, ENCRYPTED_DATA = ("1.2.840.113549.1.7." + x for x in "1236")
_contents = {}
CONTENT = Struct("ContentInfo", _content_type=OID, content=DefinedBy("_content_type", _contents, True))
_serial = Struct("IssuerAndSerialNumber", issuer=NAME, serial_number=INT)
_encrypted = Struct("EncryptedContentInfo", content_type=OID, content_encryption_algorithm=ALGORITHM, encrypted_content=Opt(Implicit(0, OCTETS)))
_recipient = Struct("RecipientInfo", version=U8, issuer_and_serial_number=_serial, key_encryption_algorithm=ALGORITHM, encrypted_key=OCTETS)
_enveloped = Struct("EnvelopedData", version=U8, recipient_infos=SetOf(_recipient), encrypted_content_info=_encrypted)
ATTRIBUTES = SetOf(ATTRIBUTE)
_signer = Struct("SignerInfo", version=U8, issuer_and_serial_number=_serial, digest_algorithm=ALGORITHM, authenticated_attributes=Opt(Implicit(0, ATTRIBUTES)), digest_encryption_algorithm=ALGORITHM, encrypted_digest=OCTETS, unauthenticated_attributes=Opt(Implicit(1, ATTRIBUTES)))
_signed = Struct("SignedData", version=U8, digest_algorithms=SetOf(ALGORITHM), content_info=CONTENT, certificates=Opt(Implicit(0, SetOf(Kept(CERTIFICATE)))), crls=Opt(Implicit(1, SetOf(SEQ))), signer_infos=SetOf(_signer))
_contents.update({DATA: Opt(Explicit(0, OCTETS)), SIGNED: Explicit(0, _signed), ENVELOPED: Explicit(0, _enveloped), ENCRYPTED_DATA: Explicit(0, Struct("EncryptedData", version=U8, encrypted_content_info=_encrypted))})

PFX = Struct("Pfx", version=U8, auth_safe=CONTENT, mac_data=Opt(Struct("MacData", mac=Struct("DigestInfo", algorithm=ALGORITHM, digest=OCTETS), salt=OCTETS, iterations=Default(U64, 1))))
CONTENTS = SequenceOf(CONTENT)
_BAGS = "1.2.840.113549.1.12.10.1."
KEY_BAG, SHROUDED_BAG, CERT_BAG, X509 = _BAGS + "1", _BAGS + "2", _BAGS + "3", "1.2.840.113549.1.9.22.1"
FRIENDLY_NAME, LOCAL_KEY, JAVA_TRUST = "1.2.840.113549.1.9.20", "1.2.840.113549.1.9.21", "2.16.840.1.113894.746875.1.1"
_cert_bag = Struct("CertBag", _cert_id=OID, cert_value=DefinedBy("_cert_id", {X509: Explicit(0, Octets(Kept(CERTIFICATE)))}, False))
_attribute = Struct("Attribute", _attr_id=OID, attr_values=DefinedBy("_attr_id", {FRIENDLY_NAME: SetOf(BMP), LOCAL_KEY: SetOf(OCTETS), JAVA_TRUST: SetOf(OID)}, False))
BAGS = SequenceOf(Struct("SafeBag", _bag_id=OID, bag_value=DefinedBy("_bag_id", {CERT_BAG: Explicit(0, _cert_bag), KEY_BAG: Explicit(0, TLV), SHROUDED_BAG: Explicit(0, ENCRYPTED)}, False), attributes=Opt(SetOf(_attribute))))


def content(kind, value): return Record(_content_type=kind, content=value)


def warn(what, e):
    import warnings
    warnings.warn(f"{what} could not be parsed as DER, falling back to parsing as BER. In the future, this may become an exception. Error details: {e}", UserWarning, stacklevel=4)
