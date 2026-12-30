"""What the tests of the package itself look at."""
import _ckeys
from cryptography.hazmat.bindings._rust import _der, _names
from cryptography.hazmat.bindings._rust._args import buf, exact
from cryptography.hazmat.bindings._rust._serial import Encoding


class TestCertificate:
    __slots__ = ("not_before_tag", "not_after_tag", "issuer_value_tags", "subject_value_tags")


def _tag(x): return x[1].tag if x[0] == "AnyString" else dict(_names._value.variants)[x[0]].tag


def test_parse_certificate(data):
    t = _der.load(_names.CERTIFICATE, exact(data, "data")).tbs_cert
    r = TestCertificate()
    r.not_before_tag, r.not_after_tag = (23 if x[0] == "UtcTime" else 24 for x in (t.validity.not_before, t.validity.not_after))
    r.issuer_value_tags, r.subject_value_tags = ([_tag(rdn[0].value) for rdn in n] for n in (t.issuer, t.subject))
    return r


def pkcs7_verify(encoding, sig, msg, certs, options):
    from cryptography.hazmat.primitives.serialization.pkcs7 import PKCS7Options
    kind = "DER" if encoding is Encoding.DER else "PEM" if encoding is Encoding.PEM else "SMIME"
    _ckeys.pkcs7_verify(kind, sig, None if msg is None else buf(msg, "msg"), [c._raw for c in certs], PKCS7Options.Text in options)
