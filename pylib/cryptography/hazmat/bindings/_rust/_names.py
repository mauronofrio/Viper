"""What certificates are made of: names, extensions, dates. From DER to the classes of cryptography.x509 and back."""
import datetime
import ipaddress

from cryptography.hazmat.bindings._rust import ObjectIdentifier, _der, _pkey
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import exact, number
from cryptography.hazmat.bindings._rust._der import BITS, BMP, BOOL, ENUM, IA5, INT, NULL, NUMERIC, OCTETS, OID, PRINTABLE, SEQ, TLV, U8, U32, U64, UINT, UNIVERSAL, UTC_TIME, UTF8, X509_TIME, Bad, Choice, Default, Explicit, Implicit, Opt, Record, SequenceOf, SetOf, Struct, Text, Tlv
from cryptography.hazmat.bindings._rust._pkey import ALGORITHM, SPKI, big


class Kept(_der.Type):
    """A structure that keeps the bytes it was read from, in raw; it can be written from them too."""

    def __init__(self, of): self.of, self.tag = of, of.tag

    def read(self, p):
        a = p.i
        v = self.of.read(p)
        v.raw = p.d[a:p.i]
        return v

    def dump(self, v): return v if type(v) is bytes else self.of.dump(v)


# Structures
TIME = Choice("Time", UtcTime=UTC_TIME, GeneralizedTime=X509_TIME)
_value = Choice("AttributeValue", UniversalString=UNIVERSAL, BmpString=BMP, PrintableString=PRINTABLE, IA5String=IA5, NumericString=NUMERIC, AnyString=TLV)
_part = Struct("AttributeTypeValue", type_id=OID, value=_value)
RDN = SetOf(_part)
NAME = SequenceOf(RDN)
_ia5, _visible = Text(22), Text(26)          # whatever UTF-8 they have
_other_name = Struct("OtherName", type_id=OID, value=Explicit(0, TLV))
GENERAL_NAME = Choice("GeneralName", OtherName=Implicit(0, _other_name), RFC822Name=Implicit(1, _ia5), DNSName=Implicit(2, _ia5), X400Address=Implicit(3, SEQ), DirectoryName=Explicit(4, NAME), EDIPartyName=Implicit(5, SEQ), UniformResourceIdentifier=Implicit(6, _ia5),
                      IPAddress=Implicit(7, OCTETS), RegisteredID=Implicit(8, OID))
_names, _names1 = SequenceOf(GENERAL_NAME), SequenceOf(GENERAL_NAME, 1)
EXTENSION = Struct("Extension", extn_id=OID, critical=Default(BOOL, False), extn_value=OCTETS)
EXTENSIONS = SequenceOf(EXTENSION)
_accesses = SequenceOf(Struct("AccessDescription", access_method=OID, access_location=GENERAL_NAME))
_text = Choice("DisplayText", IA5String=IA5, Utf8String=UTF8, VisibleString=_visible, BmpString=BMP)
_notice = Struct("NoticeReference", organization=_text, notice_numbers=SequenceOf(UINT))
_qualifier = Choice("Qualifier", CpsUri=IA5, UserNotice=Struct("UserNotice", notice_ref=Opt(_notice), explicit_text=Opt(_text)))
_policies = SequenceOf(Struct("PolicyInformation", policy_identifier=OID, policy_qualifiers=Opt(SequenceOf(Struct("PolicyQualifierInfo", policy_qualifier_id=OID, qualifier=_qualifier)))))
_subtrees = SequenceOf(Struct("GeneralSubtree", base=GENERAL_NAME, minimum=Default(Implicit(0, U64), 0), maximum=Opt(Implicit(1, U64))))
_name_constraints = Struct("NameConstraints", permitted_subtrees=Opt(Implicit(0, _subtrees)), excluded_subtrees=Opt(Implicit(1, _subtrees)))
_policy_constraints = Struct("PolicyConstraints", require_explicit_policy=Opt(Implicit(0, U64)), inhibit_policy_mapping=Opt(Implicit(1, U64)))
_template = Struct("MSCertificateTemplate", template_id=OID, major_version=Opt(U32), minor_version=Opt(U32))
_point_name = Choice("DistributionPointName", FullName=Implicit(0, _names), NameRelativeToCRLIssuer=Implicit(1, RDN))
_points = SequenceOf(Struct("DistributionPoint", distribution_point=Opt(Explicit(0, _point_name)), reasons=Opt(Implicit(1, BITS)), crl_issuer=Opt(Implicit(2, _names))))
_issuing_point = Struct("IssuingDistributionPoint", distribution_point=Opt(Explicit(0, _point_name)), only_contains_user_certs=Default(Implicit(1, BOOL), False), only_contains_ca_certs=Default(Implicit(2, BOOL), False), only_some_reasons=Opt(Implicit(3, BITS)),
                        indirect_crl=Default(Implicit(4, BOOL), False), only_contains_attribute_certs=Default(Implicit(5, BOOL), False))
_authority_key = Struct("AuthorityKeyIdentifier", key_identifier=Opt(Implicit(0, OCTETS)), authority_cert_issuer=Opt(Implicit(1, _names)), authority_cert_serial_number=Opt(Implicit(2, INT)))
_basic = Struct("BasicConstraints", ca=Default(BOOL, False), path_length=Opt(U64))
_naming = Struct("NamingAuthority", id=Opt(OID), url=Opt(IA5), text=Opt(_text))
_profession = Struct("ProfessionInfo", naming_authority=Opt(Explicit(0, _naming)), profession_items=SequenceOf(_text), profession_oids=Opt(SequenceOf(OID)), registration_number=Opt(PRINTABLE), add_profession_info=Opt(OCTETS))
_admission = Struct("Admission", admission_authority=Opt(Explicit(0, GENERAL_NAME)), naming_authority=Opt(Explicit(1, _naming)), profession_infos=SequenceOf(_profession))
_admissions = Struct("Admissions", admission_authority=Opt(GENERAL_NAME), contents_of_admissions=SequenceOf(_admission))
_period = Struct("PrivateKeyUsagePeriod", not_before=Opt(Implicit(0, X509_TIME)), not_after=Opt(Implicit(1, X509_TIME)))
_oids, _oids1, _features = SequenceOf(OID), SequenceOf(OID, 1), SequenceOf(U64)

CERTIFICATE = Struct("Certificate", tbs_cert=Kept(Struct("TbsCertificate", version=Default(Explicit(0, U8), 0), serial=INT, signature_alg=ALGORITHM, issuer=NAME, validity=Struct("Validity", not_before=TIME, not_after=TIME), subject=NAME, spki=Kept(SPKI),
                                                         issuer_unique_id=Opt(Implicit(1, BITS)), subject_unique_id=Opt(Implicit(2, BITS)), raw_extensions=Opt(Explicit(3, EXTENSIONS)))), signature_alg=ALGORITHM, signature=BITS)


# Small things
def oid(s):
    r = object.__new__(ObjectIdentifier)
    r._s = s
    return r


def oid_of(x): return exact(x, None, ObjectIdentifier)._s


def failed(e): return ValueError("error parsing asn1 value: " + e.debug())


def reading(f):
    """A function whose errors in reading DER are those of the package."""
    def g(*a):
        try:
            return f(*a)
        except Bad as e:
            raise failed(e) from None
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


def signed(b): return int.from_bytes(b, "big", signed=True)


def unsigned(n):
    if exact(n, None, int) < 0:
        raise ValueError("Negative integers are not supported")
    return big(n)


def naive(t): return datetime.datetime(*t[:6])


def aware(t): return datetime.datetime(*t[:6], tzinfo=datetime.timezone.utc)


def date(d):
    exact(d, None, datetime.datetime)
    if d.tzinfo is not None:
        d = d.astimezone(datetime.timezone.utc)
    return d.year, d.month, d.day, d.hour, d.minute, d.second


def time(d):
    d = date(d) if isinstance(d, datetime.datetime) else d
    return "GeneralizedTime" if d[0] >= 2050 else "UtcTime", d


def old_date(name, since=42):
    import warnings
    from cryptography.utils import DeprecatedIn42, DeprecatedIn43
    warnings.warn(f"Properties that return a na\xefve datetime object have been deprecated. Please switch to {name}_utc.", DeprecatedIn42 if since == 42 else DeprecatedIn43, stacklevel=3)


def not_positive(b):
    if b[0] & 128 or b == b"\0":
        import warnings
        from cryptography.utils import DeprecatedIn36
        warnings.warn("Parsed a serial number which wasn't positive (i.e., it was negative or zero), which is disallowed by RFC 5280. Loading this certificate will cause an exception in a future release of cryptography.", DeprecatedIn36, stacklevel=3)


# Names
def name_in(names):
    from cryptography import x509
    return x509.Name([rdn_in(r) for r in names])


def rdn_in(r):
    from cryptography import x509
    return x509.RelativeDistinguishedName([_attribute_in(x) for x in r])


def _attribute_in(x):
    from cryptography import x509
    from cryptography.x509.name import _ASN1_TYPE_TO_ENUM
    kind, v = x.value
    t = v.tag if kind == "AnyString" else dict(_value.variants)[kind].tag
    if t > 255:
        raise ValueError("Long-form tags are not supported in NameAttribute values")
    if t not in _ASN1_TYPE_TO_ENUM:
        raise _der.unexpected(t)
    if kind == "AnyString":
        v = v.data
        if t != 3:
            try:
                v = v.decode()
            except UnicodeDecodeError:
                raise _der.invalid() from None
    elif kind == "UniversalString":
        v = v.decode("utf_32_be")
    elif kind == "BmpString":
        v = v.decode("utf_16_be")
    return x509.NameAttribute(oid(x.type_id), v, _ASN1_TYPE_TO_ENUM[t], _validate=False)


def name_out(name): return [[_attribute_out(x) for x in r] for r in name.rdns]


def _attribute_out(x):
    from cryptography.x509.name import _ASN1Type
    t, v = x._type, x.value
    if t is _ASN1Type.BitString:
        v = "AnyString", Tlv.Value(3, exact(v, None))
    elif t is _ASN1Type.IA5String:
        v = v.encode("utf8")
        if not v.isascii():
            raise ValueError("Name attribute value must be a valid IA5String")
        v = "IA5String", v.decode()
    elif t is _ASN1Type.BMPString:
        v = "BmpString", v.encode("utf_16_be")
    elif t is _ASN1Type.UniversalString:
        v = "UniversalString", v.encode("utf_32_be")
    else:
        v = "AnyString", Tlv.Value(t.value, v.encode("utf8"))
    return Record(type_id=oid_of(x.oid), value=v)


def general_in(g):
    from cryptography import x509
    kind, v = g
    if kind == "OtherName":
        return x509.OtherName(oid(v.type_id), v.value.full)
    if kind == "RFC822Name":
        return x509.RFC822Name._init_without_validation(v)
    if kind == "DNSName":
        return x509.DNSName._init_without_validation(v)
    if kind == "DirectoryName":
        return x509.DirectoryName(name_in(v))
    if kind == "UniformResourceIdentifier":
        return x509.UniformResourceIdentifier._init_without_validation(v)
    if kind == "IPAddress":
        return x509.IPAddress(ipaddress.ip_address(v) if len(v) in (4, 16) else _network(v))
    if kind == "RegisteredID":
        return x509.RegisteredID(oid(v))
    raise x509.UnsupportedGeneralNameType("x400Address/EDIPartyName are not supported types")


def _network(v):
    if len(v) not in (8, 32):
        raise ValueError(f"Invalid IPNetwork, must be 8 bytes for IPv4 and 32 bytes for IPv6. Found length: {len(v)}")
    k = len(v) // 2
    mask = f"{int.from_bytes(v[k:], 'big'):0{k * 8}b}"
    ones = len(mask.rstrip("0"))
    if "0" in mask[:ones]:
        raise ValueError("Invalid netmask")
    return ipaddress.ip_network(f"{ipaddress.ip_address(v[:k]).exploded}/{ones}")


def generals_in(names): return [general_in(x) for x in names]


def _optional(f, v): return None if v is None else f(v)


def general_out(g):
    from cryptography import x509
    t, v = type(g), g.value
    if t is x509.DNSName or t is x509.RFC822Name or t is x509.UniformResourceIdentifier:
        return t.__name__, exact(v, None, str)
    if t is x509.DirectoryName:
        return "DirectoryName", name_out(v)
    if t is x509.OtherName:
        i = oid_of(g.type_id)
        try:
            v = _der.parse(TLV, exact(v, None))
        except Bad as e:
            raise ValueError("OtherName value must be valid DER: " + e.debug()) from None
        return "OtherName", Record(type_id=i, value=v)
    if t is x509.IPAddress:
        return "IPAddress", g._packed()
    if t is x509.RegisteredID:
        return "RegisteredID", oid_of(v)
    raise ValueError("Unsupported GeneralName type")


def generals_out(names): return [general_out(x) for x in names]


# Extensions, read
def _display(t):
    kind, v = t
    if kind == "BmpString":
        return v.decode("utf_16_be")
    if kind == "VisibleString" and not all(" " <= c <= "~" for c in v):
        import warnings
        from cryptography.utils import DeprecatedIn41
        warnings.warn("Invalid ASN.1 (UTF-8 characters in a VisibleString) in the explicit text and/or notice reference of the certificate policies extension. In a future version of cryptography, an exception will be raised.", DeprecatedIn41, stacklevel=2)
    return v


def _qualifier_in(q):
    from cryptography import x509
    kind, v = q.qualifier
    if kind == "CpsUri":
        if q.policy_qualifier_id != o.CP_CPS_URI_OID:
            raise ValueError("CpsUri ASN.1 structure found but OID did not match")
        return v
    if q.policy_qualifier_id != o.CP_USER_NOTICE_OID:
        raise ValueError("UserNotice ASN.1 structure found but OID did not match")
    text = _optional(_display, v.explicit_text)
    n = v.notice_ref
    return x509.UserNotice(None if n is None else x509.NoticeReference(_display(n.organization), [signed(x) for x in n.notice_numbers]), text)


def _reasons_in(r):
    from cryptography.x509.extensions import _REASON_BIT_MAPPING
    return None if r is None else frozenset([_REASON_BIT_MAPPING[i] for i in range(1, 9) if _bit(r, i)])


def _bit(b, i): return i // 8 < len(b[0]) and b[0][i // 8] >> 7 - i % 8 & 1 == 1


def _point_in(p):
    """The full name and the relative one."""
    if p is None:
        return None, None
    return (generals_in(p[1]), None) if p[0] == "FullName" else (None, rdn_in(p[1]))


def _points_in(b):
    from cryptography import x509
    r = []
    for p in _der.parse(_points, b):
        full, relative = _point_in(p.distribution_point)
        r.append(x509.DistributionPoint(full, relative, _reasons_in(p.reasons), _optional(generals_in, p.crl_issuer)))
    return r


def _authority_in(b):
    from cryptography import x509
    a = _der.parse(_authority_key, b)
    n = a.authority_cert_serial_number
    if n is not None:
        not_positive(n)
        n = signed(n)
    return x509.AuthorityKeyIdentifier(a.key_identifier, _optional(generals_in, a.authority_cert_issuer), n)


def _accesses_in(b):
    from cryptography import x509
    return [x509.AccessDescription(oid(a.access_method), general_in(a.access_location)) for a in _der.parse(_accesses, b)]


def _naming_in(n):
    from cryptography import x509
    return None if n is None else x509.NamingAuthority(_optional(oid, n.id), n.url, _optional(_display, n.text))


def _admissions_in(b):
    from cryptography import x509
    a = _der.parse(_admissions, b)
    authority = _optional(general_in, a.admission_authority)
    r = []
    for x in a.contents_of_admissions:
        who, naming = _optional(general_in, x.admission_authority), _naming_in(x.naming_authority)
        r.append(x509.Admission(who, naming, [x509.ProfessionInfo(_naming_in(i.naming_authority), [_display(t) for t in i.profession_items], None if i.profession_oids is None else [oid(k) for k in i.profession_oids], i.registration_number, i.add_profession_info)
                                              for i in x.profession_infos]))
    return x509.Admissions(authority, r)


def _alternative(b, field):
    try:
        v = _der.parse(_names1, b)
    except Bad as e:
        raise e.at(field)
    return generals_in(v)


def _policies_in(b):
    from cryptography import x509
    return [x509.PolicyInformation(oid(p.policy_identifier), None if p.policy_qualifiers is None else [_qualifier_in(q) for q in p.policy_qualifiers]) for p in _der.parse(_policies, b)]


def _features_in(b):
    from cryptography import x509
    from cryptography.x509.extensions import _TLS_FEATURE_TYPE_TO_ENUM
    r = []
    for x in _der.parse(_features, b):
        if x not in _TLS_FEATURE_TYPE_TO_ENUM:
            raise _der.invalid()
        r.append(_TLS_FEATURE_TYPE_TO_ENUM[x])
    return x509.TLSFeature(r)


def certificate_extension(i, b):
    """An extension of a certificate, or None."""
    from cryptography import x509
    if i == o.SUBJECT_ALTERNATIVE_NAME_OID:
        return x509.SubjectAlternativeName(_alternative(b, "subject_alternative_name"))
    if i == o.ISSUER_ALTERNATIVE_NAME_OID:
        return x509.IssuerAlternativeName(_alternative(b, "issuer_alternative_name"))
    if i == o.TLS_FEATURE_OID:
        return _features_in(b)
    if i == o.SUBJECT_KEY_IDENTIFIER_OID:
        return x509.SubjectKeyIdentifier(_der.parse(OCTETS, b))
    if i == o.EXTENDED_KEY_USAGE_OID:
        return x509.ExtendedKeyUsage([oid(x) for x in _der.parse(_oids1, b)])
    if i == o.KEY_USAGE_OID:
        k = _der.parse(BITS, b)
        return x509.KeyUsage(*[_bit(k, n) for n in range(9)])
    if i == o.AUTHORITY_INFORMATION_ACCESS_OID:
        return x509.AuthorityInformationAccess(_accesses_in(b))
    if i == o.SUBJECT_INFORMATION_ACCESS_OID:
        return x509.SubjectInformationAccess(_accesses_in(b))
    if i == o.CERTIFICATE_POLICIES_OID:
        return x509.CertificatePolicies(_policies_in(b))
    if i == o.POLICY_CONSTRAINTS_OID:
        p = _der.parse(_policy_constraints, b)
        return x509.PolicyConstraints(p.require_explicit_policy, p.inhibit_policy_mapping)
    if i == o.OCSP_NO_CHECK_OID:
        _der.parse(NULL, b)
        return x509.OCSPNoCheck()
    if i == o.INHIBIT_ANY_POLICY_OID:
        return x509.InhibitAnyPolicy(signed(_der.parse(UINT, b)))
    if i == o.BASIC_CONSTRAINTS_OID:
        p = _der.parse(_basic, b)
        return x509.BasicConstraints(p.ca, p.path_length)
    if i == o.AUTHORITY_KEY_IDENTIFIER_OID:
        return _authority_in(b)
    if i == o.CRL_DISTRIBUTION_POINTS_OID:
        return x509.CRLDistributionPoints(_points_in(b))
    if i == o.FRESHEST_CRL_OID:
        return x509.FreshestCRL(_points_in(b))
    if i == o.NAME_CONSTRAINTS_OID:
        p = _der.parse(_name_constraints, b)
        return x509.NameConstraints(*[None if t is None else [general_in(s.base) for s in t] for t in (p.permitted_subtrees, p.excluded_subtrees)])
    if i == o.MS_CERTIFICATE_TEMPLATE:
        p = _der.parse(_template, b)
        return x509.MSCertificateTemplate(oid(p.template_id), p.major_version, p.minor_version)
    if i == o.ADMISSIONS_OID:
        return _admissions_in(b)
    if i == o.PRIVATE_KEY_USAGE_PERIOD_OID:
        p = _der.parse(_period, b)
        return x509.PrivateKeyUsagePeriod(_optional(naive, p.not_before), _optional(naive, p.not_after))
    return None


def list_extension(i, b):
    """An extension of a revocation list, or None."""
    from cryptography import x509
    if i == o.CRL_NUMBER_OID:
        return x509.CRLNumber(signed(_der.parse(UINT, b)))
    if i == o.DELTA_CRL_INDICATOR_OID:
        return x509.DeltaCRLIndicator(signed(_der.parse(UINT, b)))
    if i == o.ISSUER_ALTERNATIVE_NAME_OID:
        return x509.IssuerAlternativeName(generals_in(_der.parse(_names1, b)))
    if i == o.AUTHORITY_INFORMATION_ACCESS_OID:
        return x509.AuthorityInformationAccess(_accesses_in(b))
    if i == o.AUTHORITY_KEY_IDENTIFIER_OID:
        return _authority_in(b)
    if i == o.ISSUING_DISTRIBUTION_POINT_OID:
        p = _der.parse(_issuing_point, b)
        return x509.IssuingDistributionPoint(*_point_in(p.distribution_point), p.only_contains_user_certs, p.only_contains_ca_certs, _reasons_in(p.only_some_reasons), p.indirect_crl, p.only_contains_attribute_certs)
    if i == o.FRESHEST_CRL_OID:
        return x509.FreshestCRL(_points_in(b))
    return None


_codes = {0: "unspecified", 1: "key_compromise", 2: "ca_compromise", 3: "affiliation_changed", 4: "superseded", 5: "cessation_of_operation", 6: "certificate_hold", 8: "remove_from_crl", 9: "privilege_withdrawn", 10: "aa_compromise"}


def reason(n):
    from cryptography import x509
    if n not in _codes:
        raise ValueError(f"Unsupported reason code: {n}")
    return getattr(x509.ReasonFlags, _codes[n])


def entry_extension(i, b):
    """An extension of a revoked certificate, or None."""
    from cryptography import x509
    if i == o.CRL_REASON_OID:
        return x509.CRLReason(reason(_der.parse(ENUM, b)))
    if i == o.CERTIFICATE_ISSUER_OID:
        return x509.CertificateIssuer(generals_in(_der.parse(_names, b)))
    if i == o.INVALIDITY_DATE_OID:
        return x509.InvalidityDate(naive(_der.parse(X509_TIME, b)))
    return None


def repeated(raw):
    """Raises when there are two extensions of the same kind."""
    seen = set()
    for x in raw or ():
        if x.extn_id in seen:
            from cryptography import x509
            raise x509.DuplicateExtension(f"Duplicate {x.extn_id} extension found", oid(x.extn_id))
        seen.add(x.extn_id)


@reading
def extensions_in(raw, f):
    from cryptography import x509
    repeated(raw)
    r = []
    for x in raw or ():
        i, v = oid(x.extn_id), f(x.extn_id, x.extn_value)
        r.append(x509.Extension(i, x.critical, x509.UnrecognizedExtension(i, x.extn_value) if v is None else v))
    return x509.Extensions(r)


# Extensions, written
def _from_bits(numbers):
    b = [0, 0]
    for n in numbers:
        b[n // 8] |= 128 >> n % 8
    while b and not b[-1]:
        b.pop()
    return bytes(b), (b[-1] & -b[-1]).bit_length() - 1 if b else 0


def _reasons_out(r):
    from cryptography.x509.extensions import _CRLREASONFLAGS
    return _from_bits([_CRLREASONFLAGS[x] for x in r])


def _point_out(full, relative):
    if full is not None:
        return "FullName", generals_out(full)
    return None if relative is None else ("NameRelativeToCRLIssuer", [_attribute_out(x) for x in relative])


def _utf8(s): return "Utf8String", exact(s, None, str)


def _qualifier_out(q):
    if isinstance(q, str):
        if not q.isascii():
            raise ValueError("Qualifier must be an ASCII-string.")
        return Record(policy_qualifier_id=o.CP_CPS_URI_OID, qualifier=("CpsUri", q))
    n = q.notice_reference
    if n:
        n = Record(notice_numbers=[unsigned(x) for x in n.notice_numbers], organization=_utf8(n.organization))
    return Record(policy_qualifier_id=o.CP_USER_NOTICE_OID, qualifier=("UserNotice", Record(notice_ref=n or None, explicit_text=_utf8(q.explicit_text) if q.explicit_text else None)))


def _naming_out(n):
    if n is None:
        return None
    if n.url is not None and not exact(n.url, None, str).isascii():
        raise ValueError("url value must be a valid IA5String")
    return Record(id=_optional(oid_of, n.id), url=n.url, text=_optional(_utf8, n.text))


def _profession_out(i):
    n = i.registration_number
    naming, items, oids = _naming_out(i.naming_authority), [_utf8(x) for x in i.profession_items], None if i.profession_oids is None else [oid_of(x) for x in i.profession_oids]
    if n is not None and not PRINTABLE.good(exact(n, None, str).encode()):
        raise ValueError("registration_number value must be a valid PrintableString")
    return Record(naming_authority=naming, profession_items=items, profession_oids=oids, registration_number=n, add_profession_info=exact(i.add_profession_info, None, bytes, True))


def _u64(n): return None if n is None else number(n, None)


def _timestamps_out(e):
    from cryptography.hazmat.bindings._rust.x509 import Sct
    data = [exact(x, None, Sct)._data for x in e]
    n = sum(len(x) + 2 for x in data)
    if n > 65535:
        raise ValueError("SCT list is too large to encode (must be at most 65535 bytes)")
    return OCTETS.dump(n.to_bytes(2, "big") + b"".join([len(x).to_bytes(2, "big") + x for x in data]))


def extension_out(i, e):
    """The DER of an extension, or None."""
    if i == o.BASIC_CONSTRAINTS_OID:
        return _basic.dump(Record(ca=e.ca, path_length=_u64(e.path_length)))
    if i == o.SUBJECT_KEY_IDENTIFIER_OID:
        return OCTETS.dump(exact(e.digest, None))
    if i == o.KEY_USAGE_OID:
        n = [k for k, x in enumerate((e.digital_signature, e.content_commitment, e.key_encipherment, e.data_encipherment, e.key_agreement, e.key_cert_sign, e.crl_sign)) if x]
        if e.key_agreement:
            n += [k for k, x in ((7, e.encipher_only), (8, e.decipher_only)) if x]
        return BITS.dump(_from_bits(n))
    if i == o.AUTHORITY_INFORMATION_ACCESS_OID or i == o.SUBJECT_INFORMATION_ACCESS_OID:
        return _accesses.dump([Record(access_method=oid_of(a.access_method), access_location=general_out(a.access_location)) for a in e])
    if i == o.EXTENDED_KEY_USAGE_OID or i == o.ACCEPTABLE_RESPONSES_OID:
        return _oids.dump([oid_of(x) for x in e])
    if i == o.CERTIFICATE_POLICIES_OID:
        return _policies.dump([Record(policy_qualifiers=[_qualifier_out(q) for q in p.policy_qualifiers] if p.policy_qualifiers else None, policy_identifier=oid_of(p.policy_identifier)) for p in e])
    if i == o.POLICY_CONSTRAINTS_OID:
        return _policy_constraints.dump(Record(require_explicit_policy=_u64(e.require_explicit_policy), inhibit_policy_mapping=_u64(e.inhibit_policy_mapping)))
    if i == o.NAME_CONSTRAINTS_OID:
        a, b = (None if t is None else [Record(base=general_out(g), minimum=0) for g in t] for t in (e.permitted_subtrees, e.excluded_subtrees))
        return _name_constraints.dump(Record(permitted_subtrees=a, excluded_subtrees=b))
    if i == o.INHIBIT_ANY_POLICY_OID:
        return UINT.dump(unsigned(e.skip_certs))
    if i == o.ISSUER_ALTERNATIVE_NAME_OID or i == o.SUBJECT_ALTERNATIVE_NAME_OID or i == o.CERTIFICATE_ISSUER_OID:
        return _names.dump(generals_out(e))
    if i == o.AUTHORITY_KEY_IDENTIFIER_OID:
        return _authority_key.dump(Record(key_identifier=exact(e.key_identifier, None, bytes, True), authority_cert_issuer=_optional(generals_out, e.authority_cert_issuer), authority_cert_serial_number=_optional(unsigned, e.authority_cert_serial_number)))
    if i == o.FRESHEST_CRL_OID or i == o.CRL_DISTRIBUTION_POINTS_OID:
        return _points.dump([Record(crl_issuer=_optional(generals_out, p.crl_issuer), distribution_point=_point_out(p.full_name, p.relative_name), reasons=_optional(_reasons_out, p.reasons)) for p in e])
    if i == o.OCSP_NO_CHECK_OID or i == o.PRECERT_POISON_OID:
        return NULL.dump(())
    if i == o.TLS_FEATURE_OID:
        return _features.dump([number(x.value, None) for x in e])
    if i == o.PRECERT_SIGNED_CERTIFICATE_TIMESTAMPS_OID or i == o.SIGNED_CERTIFICATE_TIMESTAMPS_OID:
        return _timestamps_out(e)
    if i == o.CRL_REASON_OID:
        from cryptography.x509.extensions import _CRL_ENTRY_REASON_ENUM_TO_CODE
        return ENUM.dump(_CRL_ENTRY_REASON_ENUM_TO_CODE[e.reason])
    if i == o.INVALIDITY_DATE_OID:
        return X509_TIME.dump(date(e.invalidity_date_utc))
    if i == o.CRL_NUMBER_OID or i == o.DELTA_CRL_INDICATOR_OID:
        return UINT.dump(unsigned(e.crl_number))
    if i == o.ISSUING_DISTRIBUTION_POINT_OID:
        reasons = _reasons_out(e.only_some_reasons) if e.only_some_reasons else None
        return _issuing_point.dump(Record(distribution_point=_point_out(e.full_name or None, e.relative_name or None), indirect_crl=e.indirect_crl, only_contains_attribute_certs=e.only_contains_attribute_certs, only_contains_ca_certs=e.only_contains_ca_certs,
                                          only_contains_user_certs=e.only_contains_user_certs, only_some_reasons=reasons))
    if i == o.NONCE_OID:
        return OCTETS.dump(exact(e.nonce, None))
    if i == o.MS_CERTIFICATE_TEMPLATE:
        return _template.dump(Record(template_id=oid_of(e.template_id), major_version=None if e.major_version is None else number(e.major_version, None, 32), minor_version=None if e.minor_version is None else number(e.minor_version, None, 32)))
    if i == o.ADMISSIONS_OID:
        return _admissions.dump(Record(admission_authority=_optional(general_out, e.authority), contents_of_admissions=[
            Record(admission_authority=_optional(general_out, a.admission_authority), naming_authority=_naming_out(a.naming_authority), profession_infos=[_profession_out(x) for x in a.profession_infos]) for a in e]))
    if i == o.PRIVATE_KEY_USAGE_PERIOD_OID:
        return _period.dump(Record(not_before=_optional(date, e.not_before), not_after=_optional(date, e.not_after)))
    return None


def extensions_out(every):
    from cryptography import x509
    r = []
    for x in every:
        i, v = oid_of(x.oid), x.value
        data = exact(v.public_bytes(), None) if isinstance(v, (x509.UnrecognizedExtension, x509.CustomExtensionType)) else extension_out(i, v)
        if data is None:
            raise NotImplementedError(f"Extension not supported: {i}")
        r.append(Record(extn_id=i, critical=exact(x.critical, None, bool), extn_value=data))
    return r or None
