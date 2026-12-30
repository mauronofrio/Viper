"""Chains of certificates: from one that is given to one that is trusted, with the rules of the public Web."""
import datetime
import ipaddress

from cryptography.hazmat.bindings._rust import _der, _names, _pem, _pkey, _sign
from cryptography.hazmat.bindings._rust import _oids as o
from cryptography.hazmat.bindings._rust._args import Enum, enum, exact, number
from cryptography.hazmat.bindings._rust._der import BITS, OCTETS
from cryptography.hazmat.bindings._rust._names import NAME, date, failed, naive, oid, oid_of
from cryptography.hazmat.bindings._rust._pkey import algorithm


class VerificationError(Exception):
    __module__ = "cryptography.hazmat.bindings._rust.x509"


class Criticality(Enum):
    __module__ = "cryptography.x509.verification"
    __slots__ = ()
    __hash__ = None


enum(Criticality, "CRITICAL AGNOSTIC NON_CRITICAL")


class _Refused(Exception):
    """Why a chain is not good; a fatal one ends the search."""

    def __init__(self, text, fatal=False, exhausted=False):
        self.text, self.fatal, self.exhausted, self.cert = "fatal error: " + text if fatal else text, fatal, exhausted, None

    def __str__(self): return self.text


def _bad_extension(i, reason): return _Refused(f"invalid extension: {o.NAMES[i]} ({i}): {reason}" if i in o.NAMES else f"invalid extension: {i}: {reason}")


def _read(of, x):
    try:
        return _der.parse(of, x.extn_value)
    except _der.Bad as e:
        raise _Refused(str(e)) from None


def _extensions(c):
    r = {}
    for x in c._c.tbs_cert.raw_extensions or ():
        if x.extn_id in r:
            raise _bad_extension(x.extn_id, "duplicate extension")
        r[x.extn_id] = x
    return r


# Names
_letters = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")
_mailbox = _letters | frozenset("!#$%&'*+-/=?^_`{|}~")


def _dns(s):
    """The labels of a name of a host, in lower case, or None."""
    if not s or len(s) > 253:
        return None
    r = s.split(".")
    for x in r:
        if not x or len(x) > 63 or x[0] == "-" or x[-1] == "-" or not _letters.issuperset(x):
            return None
    return s.lower().split(".")


def _pattern(s):
    """Whether it stands for any first label, and the labels; or None."""
    any_ = s.startswith("*.")
    r = _dns(s[2:] if any_ else s)
    return None if r is None else (any_, r)


def _matches(p, name): return p[1] == (name[1:] if p[0] else name) and (not p[0] or len(name) > 1)


def _under(name, base): return name[-len(base):] == base


def _address(s):
    try:
        return None if "%" in s else ipaddress.ip_address(s).packed
    except ValueError:
        return None


def _ip_constraint(b):
    if len(b) not in (8, 32):
        return None
    k = len(b) // 2
    bits = f"{int.from_bytes(b[k:], 'big'):0{k * 8}b}"
    return None if "01" in bits else (b[:k], b[k:])


def _email(s):
    local, at, domain = s.partition("@")
    d = _dns(domain) if at else None
    if d is None or not all(x and _mailbox.issuperset(x) for x in local.split(".")):
        return None
    return local, d


def _email_matches(c, name):
    """Whether a constraint on addresses holds; None when it is not one."""
    if c.startswith("."):
        d = _dns(c[1:])
        return None if d is None else len(name[1]) > len(d) and _under(name[1], d)
    if (e := _email(c)) is not None:
        return e == name
    d = _dns(c)
    return None if d is None else name[1] == d


def _applies(excluded, constraint, san):
    """Whether a constraint holds for a name; None when they are of different kinds."""
    (kind, c), (other, n) = constraint, san
    if kind != other:
        return None
    if kind == "DNSName":
        base, p = _dns(c), _pattern(n)
        if p is None:
            raise _Refused(f"unsatisfiable DNS name constraint: malformed SAN {n}")
        if base is None:
            raise _Refused(f"malformed DNS name constraint: {c}")
        return _under(p[1], base) or excluded and p[0] and _matches(p, base)
    if kind == "IPAddress":
        net = _ip_constraint(c)
        if len(n) not in (4, 16):
            raise _Refused(f"unsatisfiable IP name constraint: malformed SAN {list(n)}")
        if net is None:
            raise _Refused(f"malformed IP name constraints: {list(c)}")
        return len(n) == len(net[0]) and all((a ^ b) & m == 0 for a, b, m in zip(n, *net))
    if kind == "RFC822Name":
        e = _email(n)
        if e is None:
            raise _Refused(f"unsatisfiable RFC822 name constraint: malformed SAN {_pem._quoted(n)}")
        r = _email_matches(c, e)
        if r is None:
            raise _Refused(f"malformed RFC822 name constraints: {_pem._quoted(c)}")
        return r
    raise _Refused("unsupported name constraint")


class _Budget:
    def __init__(self): self.names, self.signatures = 1 << 20, 1 << 7

    def name(self):
        if not self.names:
            raise _Refused("Exceeded maximum name constraint check limit", True)
        self.names -= 1

    def signature(self):
        if not self.signatures:
            raise _Refused("Exceeded maximum signature check limit", True)
        self.signatures -= 1


def _san(extensions):
    x = extensions.get(o.SUBJECT_ALTERNATIVE_NAME_OID)
    return None if x is None else _read(_names._names1, x)


def _constrain(n, chain, budget):
    """Checks the constraints on the names of a chain: (names, the rest) from the last certificate to the first."""
    every = []
    while chain is not None:
        sans, chain = chain
        every.append(sans or ())
    for sans in reversed(every):
        for san in sans:
            permit = True
            for p in n.permitted_subtrees or ():
                budget.name()
                r = _applies(False, p.base, san)
                if r is not None:
                    permit = r
                    if r:
                        break
            if not permit:
                raise _Refused("no permitted name constraints matched SAN")
            for p in n.excluded_subtrees or ():
                budget.name()
                if _applies(True, p.base, san):
                    raise _Refused("excluded name constraint matched SAN")


# Extensions
def _access(policy, cert, x):
    if x is not None:
        _read(_names._accesses, x)


def _ca_authority(policy, cert, x):
    if x is not None and _read(_names._authority_key, x).key_identifier is None:
        raise _Refused("authorityKeyIdentifier must contain keyIdentifier")


def _ca_usage(policy, cert, x):
    if not _names._bit(_read(BITS, x), 5):
        raise _Refused("keyUsage.keyCertSign must be asserted in a CA certificate")


def _ca_constraints(policy, cert, x):
    if x is not None:
        n = _read(_names._name_constraints, x)
        if not n.permitted_subtrees and not n.excluded_subtrees:
            raise _Refused("nameConstraints must have non-empty permittedSubtrees or excludedSubtrees")


def _ca_purposes(policy, cert, x):
    if x is not None:
        every = _read(_names._oids1, x)
        if policy._purpose not in every and o.EKU_ANY_KEY_USAGE_OID not in every:
            raise _Refused("Neither EKU nor anyEKU could be found")


def _ee_basic(policy, cert, x):
    if x is not None and _read(_names._basic, x).ca:
        raise _Refused("basicConstraints.cA must not be asserted in an EE certificate")


def _ee_names(policy, cert, x):
    empty = not cert._c.tbs_cert.subject
    if empty and not x.critical:
        raise _Refused("EE subjectAltName MUST be critical when subject is empty")
    if not empty and x.critical:
        raise _Refused("EE subjectAltName MUST NOT be critical when subject is nonempty")


def _ee_purposes(policy, cert, x):
    if x is not None and policy._purpose not in _read(_names._oids1, x):
        raise _Refused("required EKU not found")


def _ee_usage(policy, cert, x):
    if x is not None and _names._bit(_read(BITS, x), 5):
        raise _Refused("EE keyUsage must not assert keyCertSign")


def _error(e): return str(failed(e)) if isinstance(e, _der.Bad) else f"{type(e).__qualname__}: {e}"


def _calling(f):
    """What calls a validator that is a function of the program."""
    def check(policy, cert, x):
        from cryptography.hazmat.bindings._rust.x509 import _certificate_extension
        from cryptography.x509 import UnrecognizedExtension
        v = None
        if x is not None:
            try:
                v = _certificate_extension(x.extn_id, x.extn_value)
                if v is None:
                    v = UnrecognizedExtension(oid(x.extn_id), x.extn_value)
            except Exception as e:
                raise _Refused(f"{_error(e)} (while converting Extension to Python object)") from None
        try:
            r = f(policy, cert, v)
        except BaseException as e:
            raise _Refused("Python extension validator failed: " + _error(e)) from None
        if r is not None:
            raise _Refused("Python validator must return None.")
    return check


_order = o.AUTHORITY_INFORMATION_ACCESS_OID, o.AUTHORITY_KEY_IDENTIFIER_OID, o.SUBJECT_KEY_IDENTIFIER_OID, o.KEY_USAGE_OID, o.SUBJECT_ALTERNATIVE_NAME_OID, o.BASIC_CONSTRAINTS_OID, o.NAME_CONSTRAINTS_OID, o.EXTENDED_KEY_USAGE_OID
_critical, _any, _not_critical = Criticality.CRITICAL, Criticality.AGNOSTIC, Criticality.NON_CRITICAL
# The rules: whether it has to be there (None when it must not), whether it is critical, and what checks it
_permissive = (False, _any, None),
_for_ca = (False, _not_critical, _access), (False, _not_critical, _ca_authority), (False, _not_critical, None), (True, _any, _ca_usage), (False, _any, None), (True, _critical, None), (False, _any, _ca_constraints), (False, _not_critical, _ca_purposes)
_for_ee = (False, _not_critical, _access), (True, _not_critical, None), (False, _any, None), (False, _any, _ee_usage), (True, _any, _ee_names), (False, _any, _ee_basic), (None, _any, None), (False, _not_critical, _ee_purposes)


class ExtensionPolicy:
    __module__ = "cryptography.x509.verification"
    __slots__ = ("_rules", "_set")
    __new__ = _pkey.cannot_make

    @classmethod
    def _new(cls, rules, done=frozenset()):
        r = object.__new__(cls)
        r._rules, r._set = rules, done
        return r

    @staticmethod
    def permit_all(): return ExtensionPolicy._new(dict.fromkeys(_order, _permissive[0]))

    @staticmethod
    def webpki_defaults_ca(): return ExtensionPolicy._new(dict(zip(_order, _for_ca)))

    @staticmethod
    def webpki_defaults_ee(): return ExtensionPolicy._new(dict(zip(_order, _for_ee)))

    def _with(self, extension_type, *rule):
        from cryptography.x509 import ExtensionType
        if not issubclass(exact(extension_type, "extension_type", type), ExtensionType):
            raise TypeError("extension_type must be a subclass of ExtensionType")
        i = oid_of(extension_type.oid)
        if i in self._set:
            raise ValueError(f"ExtensionPolicy already configured for extension with OID {i}")
        return ExtensionPolicy._new(self._rules | {i: rule}, self._set | {i})

    def require_not_present(self, extension_type): return self._with(extension_type, None, _any, None)

    def may_be_present(self, extension_type, criticality, validator_cb):
        return self._with(extension_type, False, exact(criticality, "criticality", Criticality), None if validator_cb is None else _calling(validator_cb))

    def require_present(self, extension_type, criticality, validator_cb):
        return self._with(extension_type, True, exact(criticality, "criticality", Criticality), None if validator_cb is None else _calling(validator_cb))

    def _permits(self, policy, cert, extensions):
        for i, x in extensions.items():
            if i in self._rules:
                self._check(i, policy, cert, x)
            elif x.critical:
                raise _bad_extension(i, "certificate contains unaccounted-for critical extensions")
        for i in self._rules:
            if i not in extensions:
                self._check(i, policy, cert, None)

    def _check(self, i, policy, cert, x):
        there, criticality, f = self._rules[i]
        if x is None:
            if there:
                raise _bad_extension(i, "Certificate is missing required extension")
        elif there is None:
            raise _bad_extension(i, "Certificate contains prohibited extension")
        elif criticality is not _any and x.critical != (criticality is _critical):
            raise _bad_extension(i, "Certificate extension has incorrect criticality")
        if f is not None:
            f(policy, cert, x)


# The policy
def _pss(h, salt):
    a = algorithm(h, ())
    return algorithm(o.RSASSA_PSS_OID, _der.Record(hash_algorithm=a, mask_gen_algorithm=_der.Record(oid=o.MGF1_OID, params=a), salt_length=salt, _trailer_field=None))


_mldsa = [algorithm(x) for x in (o.ML_DSA_44_OID, o.ML_DSA_65_OID, o.ML_DSA_87_OID)]
_good_keys = [algorithm(o.RSA_OID, ()), *[algorithm(o.EC_OID, ("NamedCurve", x)) for x in (o.EC_SECP256R1, o.EC_SECP384R1, o.EC_SECP521R1)], *_mldsa]
_good_signatures = [*[algorithm(x, ()) for x in (o.RSA_WITH_SHA256_OID, o.RSA_WITH_SHA384_OID, o.RSA_WITH_SHA512_OID)], _pss(o.SHA256_OID, 32), _pss(o.SHA384_OID, 48), _pss(o.SHA512_OID, 64),
                    *[algorithm(x) for x in (o.ECDSA_WITH_SHA256_OID, o.ECDSA_WITH_SHA384_OID, o.ECDSA_WITH_SHA512_OID)], *_mldsa]


class Policy:
    __module__ = "cryptography.x509.verification"
    __slots__ = ("_subject", "_name", "_time", "_depth", "_purpose", "_ca", "_ee")
    __new__ = _pkey.cannot_make

    @property
    def max_chain_depth(self): return self._depth

    @property
    def subject(self): return self._subject

    @property
    def validation_time(self): return naive(self._time)

    @property
    def extended_key_usage(self): return oid(self._purpose)

    @property
    def minimum_rsa_modulus(self): return 2048

    def _basic(self, c):
        t = c._c.tbs_cert
        if t.version != 2:
            raise _Refused("certificate must be an X509v3 certificate")
        if c._c.signature_alg != t.signature_alg:
            raise _Refused("mismatch between signatureAlgorithm and SPKI algorithm")
        if len(t.serial) > 21:
            raise _Refused("certificate must have a serial between 1 and 20 octets")
        if t.serial[0] > 127:
            raise _Refused("certificate serial number cannot be negative")
        if not t.issuer:
            raise _Refused("certificate must have a non-empty Issuer")
        times = t.validity.not_before, t.validity.not_after
        for kind, v in times:
            if kind == "GeneralizedTime" and 1950 <= v[0] < 2050:
                raise _Refused("validity dates between 1950 and 2049 must be UtcTime")
        if not times[0][1] <= self._time <= times[1][1]:
            raise _Refused("cert is not valid at validation time")

    def _permits_ca(self, c, depth, extensions):
        self._basic(c)
        x = extensions.get(o.BASIC_CONSTRAINTS_OID)
        if x is None:
            raise _bad_extension(o.BASIC_CONSTRAINTS_OID, "missing required extension: CA certificate has no basicConstraints")
        b = _read(_names._basic, x)
        if b.path_length is not None and depth > b.path_length:
            raise _Refused("path length constraint violated")
        if not b.ca:
            raise _Refused("basicConstraints.cA must be asserted in a CA certificate")
        self._ca._permits(self, c, extensions)

    def _permits_ee(self, c, extensions):
        self._basic(c)
        if self._name is not None:
            kind, name = self._name
            sans = _san(extensions)
            if sans is None:
                raise _Refused("missing required extension: leaf server certificate has no subjectAltName")
            for k, v in sans:
                if k == kind and (v == name if k == "IPAddress" else (p := _pattern(v)) is not None and _matches(p, name)):
                    break
            else:
                raise _Refused("leaf certificate has no matching subjectAltName for " + (str(ipaddress.ip_address(name)) if kind == "IPAddress" else self._subject.value))
        self._ee._permits(self, c, extensions)

    def _valid_issuer(self, issuer, child, depth, extensions, budget):
        try:
            self._permits_ca(issuer, depth, extensions)
        except _Refused as e:
            e.cert = issuer
            raise
        spki, a = issuer._c.tbs_cert.spki, child._c.signature_alg
        if spki.algorithm not in _good_keys:
            raise _Refused(f"Forbidden public key algorithm: {_shown(spki.algorithm)}")
        if a not in _good_signatures:
            raise _Refused(f"Forbidden signature algorithm: {_shown(a)}")
        try:
            key = issuer.public_key()
        except Exception:
            raise _Refused("issuer has malformed public key") from None
        if spki.algorithm.oid == o.RSA_OID and key.key_size < 2048:
            raise _Refused("RSA key is too weak")
        budget.signature()
        try:
            _sign.verify(key, a, child._c.signature[0], child._c.tbs_cert.raw)
        except Exception:
            raise _Refused("signature does not match") from None


def _shown(a):
    """An algorithm, as near as it can be to what Rust shows."""
    return f"{o.NAMES.get(a.oid, 'Unknown OID')} ({a.oid})"


# What is used from outside
class Store:
    __module__ = "cryptography.hazmat.bindings._rust.x509"
    __slots__ = ("_by_subject",)

    def __init__(self, certs):
        certs = _certificates(certs, "certs")
        if not certs:
            raise ValueError("can't create an empty store")
        self._by_subject = {}
        for c in certs:
            self._by_subject.setdefault(NAME.dump(c._c.tbs_cert.subject), []).append(c)


def _certificates(x, name):
    from cryptography.hazmat.bindings._rust._args import _note
    from cryptography.hazmat.bindings._rust.x509 import Certificate
    if isinstance(x, str):
        raise _note(TypeError("Can't extract `str` to `Vec`"), name)
    if not hasattr(type(x), "__len__") or not hasattr(type(x), "__getitem__") or isinstance(x, (dict, set, frozenset)):
        raise _note(TypeError(f"'{type(x).__name__}' object is not an instance of 'Sequence'"), name)
    return [exact(c, name, Certificate) for c in x]


class _Search:
    def __init__(self, intermediates, policy, store):
        self.intermediates, self.policy, self.store, self.budget = intermediates, policy, store._by_subject, _Budget()

    def issuers(self, c, extensions):
        issuer = c._c.tbs_cert.issuer
        every = self.store.get(NAME.dump(issuer), []) + [x for x in self.intermediates if x._c.tbs_cert.subject == issuer]
        want = _quietly(_names._authority_key, extensions.get(o.AUTHORITY_KEY_IDENTIFIER_OID))
        want = None if want is None else want.key_identifier

        def far(x):
            try:
                have = _quietly(OCTETS, _extensions(x).get(o.SUBJECT_KEY_IDENTIFIER_OID))
            except _Refused:
                have = None
            return 1 if want is None or have is None else 0 if want == have else 2
        return sorted(every, key=far)

    def build(self, c, depth, extensions, names):
        x = extensions.get(o.NAME_CONSTRAINTS_OID)
        if x is not None:
            n = _read(_names._name_constraints, x)
            if x.critical and any(s.base[0] == "DirectoryName" for t in (n.permitted_subtrees, n.excluded_subtrees) for s in t or ()):
                raise _Refused("critical nameConstraints extension contains an unsupported directoryName constraint", True)
            _constrain(n, names, self.budget)
        if any(c._raw == x._raw for x in self.store.get(NAME.dump(c._c.tbs_cert.subject), ())):
            return [c]
        if depth > self.policy._depth:
            raise _Refused("chain construction exceeds max depth")
        last = None
        for issuer in self.issuers(c, extensions):
            more = _extensions(issuer)
            try:
                self.policy._valid_issuer(issuer, c, depth, more, self.budget)
            except _Refused as e:
                last = e
                continue
            if depth == 255:
                raise _Refused("current depth calculation overflowed")
            t = issuer._c.tbs_cert
            above = None if t.issuer == t.subject else _san(more), names
            try:
                return [c, *self.build(issuer, depth + 1, more, above)]
            except _Refused as e:
                if e.fatal:
                    raise
                last = e
        if last is None:
            last = "all candidates exhausted with no interior errors"
        raise _Refused(last.text if isinstance(last, _Refused) and last.exhausted else f"candidates exhausted: {last}", exhausted=True)


def _quietly(of, x):
    try:
        return None if x is None else _der.parse(of, x.extn_value)
    except _der.Bad:
        return None


def _verify(verifier, leaf, intermediates):
    from cryptography.hazmat.bindings._rust.x509 import Certificate
    exact(leaf, "leaf", Certificate)
    s = _Search(_certificates(intermediates, "intermediates"), verifier._policy, verifier._store)
    try:
        extensions = _extensions(leaf)
        try:
            verifier._policy._permits_ee(leaf, extensions)
        except _Refused as e:
            e.cert = leaf
            raise
        return s.build(leaf, 0, extensions, (_san(extensions), None)), extensions
    except _Refused as e:
        text = f"validation failed: {e}" + ("" if e.cert is None else f" (encountered processing {e.cert!r})")
    raise VerificationError(text)


class _Verifier:
    __slots__ = ("_policy", "_store")
    __new__ = _pkey.cannot_make

    @property
    def policy(self): return self._policy

    @property
    def store(self): return self._store


class ServerVerifier(_Verifier):
    __module__ = "cryptography.hazmat.bindings._rust.x509"
    __slots__ = ()

    def verify(self, leaf, intermediates): return _verify(self, leaf, intermediates)[0]


class VerifiedClient:
    __module__ = "cryptography.hazmat.bindings._rust.x509"
    __slots__ = ("_subjects", "_chain")
    __new__ = _pkey.cannot_make

    @property
    def subjects(self): return self._subjects

    @property
    def chain(self): return self._chain


class ClientVerifier(_Verifier):
    __module__ = "cryptography.hazmat.bindings._rust.x509"
    __slots__ = ()

    def verify(self, leaf, intermediates):
        chain, extensions = _verify(self, leaf, intermediates)
        r = object.__new__(VerifiedClient)
        x = extensions.get(o.SUBJECT_ALTERNATIVE_NAME_OID)
        r._subjects, r._chain = None if x is None else _names.generals_in(_der.load(_names._names1, x.extn_value)), chain
        return r


class PolicyBuilder:
    __module__ = "cryptography.x509.verification"
    __slots__ = ("_time", "_store", "_depth", "_ca", "_ee")

    def __init__(self): self._time = self._store = self._depth = self._ca = self._ee = None

    def _with(self, name, what, *values):
        if getattr(self, name[0]) is not None:
            raise ValueError(f"The {what} may only be set once.")
        r = PolicyBuilder()
        for n in self.__slots__:
            setattr(r, n, getattr(self, n))
        for n, v in zip(name, values):
            setattr(r, n, v)
        return r

    def time(self, time):
        exact(time, "time", datetime.datetime)
        return self._with(("_time",), "validation time", date(time))

    def store(self, store): return self._with(("_store",), "trust store", exact(store, "store", Store))

    def max_chain_depth(self, max_chain_depth): return self._with(("_depth",), "maximum chain depth", number(max_chain_depth, "max_chain_depth", 8))

    def extension_policies(self, *, ca_policy, ee_policy): return self._with(("_ca", "_ee"), "extension policies", exact(ca_policy, "ca_policy", ExtensionPolicy), exact(ee_policy, "ee_policy", ExtensionPolicy))

    def _build(self, cls, what, purpose, subject, name=None):
        if self._store is None:
            raise ValueError(f"A {what} verifier must have a trust store.")
        p = object.__new__(Policy)
        p._subject, p._purpose = subject, purpose
        p._name = None if name is None else name(subject)
        p._time = date(datetime.datetime.now(datetime.timezone.utc)) if self._time is None else self._time
        p._depth = 8 if self._depth is None else self._depth
        p._ca, p._ee = self._ca or ExtensionPolicy.webpki_defaults_ca(), self._ee or ExtensionPolicy.webpki_defaults_ee()
        if not p._ca._rules[o.BASIC_CONSTRAINTS_OID][0]:
            raise ValueError("A CA extension policy must require the basicConstraints extension to be present.")
        if name is not None and not p._ee._rules[o.SUBJECT_ALTERNATIVE_NAME_OID][0]:
            raise ValueError("An EE extension policy used for server verification must require the subjectAltName extension to be present.")
        r = object.__new__(cls)
        r._policy, r._store = p, self._store
        return r

    def build_client_verifier(self): return self._build(ClientVerifier, "client", o.EKU_CLIENT_AUTH_OID, None)

    def build_server_verifier(self, subject): return self._build(ServerVerifier, "server", o.EKU_SERVER_AUTH_OID, subject, _named)


def _named(subject):
    from cryptography.x509 import DNSName, IPAddress
    if isinstance(subject, DNSName):
        v = exact(subject.value, None, str)
        if _address(v) is not None:
            raise ValueError("IP addresses must be passed as an IPAddress subject, not a DNSName")
        name = _dns(v)
        if name is None:
            raise ValueError("invalid domain name")
        return "DNSName", name
    if isinstance(subject, IPAddress):
        v = subject._packed()
        if len(v) not in (4, 16):
            raise ValueError("invalid IP address")
        return "IPAddress", v
    raise TypeError("unsupported subject type")
