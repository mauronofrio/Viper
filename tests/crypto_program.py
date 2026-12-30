"""What tests/test_cryptography.py runs with Python and with Viper. Prints nothing that is random or that depends on the version of OpenSSL."""
import warnings

from cryptography.fernet import Fernet, MultiFernet
from cryptography.hazmat.primitives import cmac, constant_time, hashes, hmac, keywrap, padding, poly1305
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric import dh, dsa, ec, ed448, ed25519, rsa, utils, x448, x25519
from cryptography.hazmat.primitives.asymmetric import padding as pads
from cryptography.hazmat.primitives.ciphers import Cipher, aead, algorithms, modes
from cryptography.hazmat.primitives.kdf import concatkdf, hkdf, kbkdf, pbkdf2, scrypt, x963kdf

warnings.simplefilter("ignore")


def show(name, f, *a, **k):
    try:
        r = f(*a, **k)
        r = r.hex() if isinstance(r, bytes) else type(r).__name__ if type(r).__module__.startswith("cryptography") else r
        print(name, r)
    except Exception as e:
        print(name, type(e).__module__, type(e).__name__, e, getattr(e, "__notes__", None))


data, key, iv = bytes(range(256)), bytes(range(64)), bytes(range(16))

# Digests, codes, keys from passwords
for a in (hashes.SHA1(), hashes.SHA256(), hashes.SHA512_256(), hashes.SHA3_384(), hashes.BLAKE2b(64), hashes.MD5(), hashes.SHAKE128(20)):
    h = hashes.Hash(a)
    h.update(data)
    c = h.copy()
    show(a.name, h.finalize)
    show("again", h.finalize)
    c.update(bytearray(b"x"))
    show("copy", c.finalize)
show("text", hashes.Hash(hashes.SHA256()).update, "text")
h = hmac.HMAC(key, hashes.SHA256())
h.update(data)
show("hmac", h.copy().finalize)
show("wrong", h.verify, b"no")
c = cmac.CMAC(algorithms.AES(key[:16]))
c.update(data)
show("cmac", c.finalize)
show("poly1305", poly1305.Poly1305.generate_tag, key[:32], data)
show("equal", constant_time.bytes_eq, b"a", b"a")
S2 = hashes.SHA256()
show("pbkdf2", pbkdf2.PBKDF2HMAC(S2, 40, b"salt", 1000).derive, b"password")
show("scrypt", scrypt.Scrypt(b"salt", 32, 1024, 8, 1).derive, b"password")
show("hkdf", hkdf.HKDF(S2, 70, b"salt", b"info").derive, b"key")
show("hkdf long", hkdf.HKDF, S2, 100000, None, None)
show("x963", x963kdf.X963KDF(S2, 50, b"info").derive, b"key")
show("concat", concatkdf.ConcatKDFHash(S2, 50, b"info").derive, b"key")
show("kbkdf", kbkdf.KBKDFHMAC(S2, kbkdf.Mode.CounterMode, 50, 4, 4, kbkdf.CounterLocation.BeforeFixed, b"label", b"context", None).derive, b"key")
show("wrong", pbkdf2.PBKDF2HMAC(S2, 32, b"salt", 10).verify, b"password", bytes(32))

# Ciphers
for name, a, m in (("cbc", algorithms.AES(key[:32]), modes.CBC(iv)), ("ctr", algorithms.AES(key[:16]), modes.CTR(iv)), ("ecb", algorithms.AES(key[:24]), modes.ECB()), ("xts", algorithms.AES(key), modes.XTS(iv)), ("chacha", algorithms.ChaCha20(key[:32], iv), None)):
    e = Cipher(a, m).encryptor()
    r = e.update(data[:40]) + e.update(data[40:]) + e.finalize()
    d = Cipher(a, m).decryptor()
    print(name, r.hex(), d.update(r) + d.finalize() == data)
e = Cipher(algorithms.AES(key[:16]), modes.CBC(iv)).encryptor()
e.update(b"short")
show("block", e.finalize)
e = Cipher(algorithms.AES(key[:16]), modes.GCM(iv[:12])).encryptor()
e.authenticate_additional_data(b"more")
print("gcm", (e.update(data) + e.finalize()).hex(), e.tag.hex())
for A in (aead.AESGCM, aead.AESCCM, aead.ChaCha20Poly1305, aead.AESSIV):
    x = A(key[:32])
    r = x.encrypt(iv[:12], data, b"more") if A is not aead.AESSIV else x.encrypt(data, [b"more", b"and"])
    print(A.__name__, r.hex(), (x.decrypt(iv[:12], r, b"more") if A is not aead.AESSIV else x.decrypt(r, [b"more", b"and"])) == data)
show("tag", aead.AESGCM(key[:32]).decrypt, iv[:12], data, None)
show("nonce", aead.AESGCM(key[:32]).encrypt, b"", data, None)
show("wrap", keywrap.aes_key_wrap, key[:16], key[:32])
show("wrap", keywrap.aes_key_wrap_with_padding, key[:16], key[:33])
p = padding.PKCS7(128).unpadder()
p.update(b"not padded......")
show("padding", p.finalize)
f = Fernet(b"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=")
t = f._encrypt_from_parts(b"hello", 1700000000, iv)
print(t, f.decrypt(t), f.extract_timestamp(t), MultiFernet([Fernet(Fernet.generate_key()), f]).decrypt(t))
show("fernet", f.decrypt, t[:-4] + b"AAA=")
show("old", f.decrypt_at_time, t, 10, 1700000011)

# RSA
p, q, e = (3 << 1022) + 1037, (7 << 1021) + 309, 65537
d = pow(e, -1, (p - 1) * (q - 1))
r = rsa.RSAPrivateNumbers(p, q, d, rsa.rsa_crt_dmp1(d, p), rsa.rsa_crt_dmq1(d, q), rsa.rsa_crt_iqmp(p, q), rsa.RSAPublicNumbers(e, p * q)).private_key()
u = r.public_key()
print(r.key_size, r.private_numbers() == r.private_numbers(), u.public_numbers().e, isinstance(r, rsa.RSAPrivateKey))
show("sign", r.sign, data, pads.PKCS1v15(), S2)
show("prehashed", r.sign, key[:32], pads.PKCS1v15(), utils.Prehashed(S2))
PSS = pads.PSS(pads.MGF1(S2), pads.PSS.MAX_LENGTH)
show("verify", u.verify, r.sign(data, PSS, S2), data, PSS, S2)
show("verify", u.verify, r.sign(data, PSS, S2), b"other", PSS, S2)
show("auto", r.sign, data, pads.PSS(pads.MGF1(S2), pads.PSS.AUTO), S2)
for P in (pads.PKCS1v15(), pads.OAEP(pads.MGF1(S2), S2, b"label")):
    show("crypt", r.decrypt, u.encrypt(b"secret", P), P)
show("size", r.decrypt, b"short", pads.PKCS1v15())
show("numbers", rsa.RSAPublicNumbers(4, 15).public_key)
print(rsa.generate_private_key(65537, 1024).key_size)

# Elliptic curves
for C in (ec.SECP256R1, ec.SECP384R1, ec.SECP521R1, ec.SECP256K1):
    a, b = ec.derive_private_key(123456789, C()), ec.derive_private_key(987654321, C())
    show(C.name, a.exchange, ec.ECDH(), b.public_key())
    show("verify", a.public_key().verify, a.sign(data, ec.ECDSA(S2)), data, ec.ECDSA(S2))
    show("verify", b.public_key().verify, a.sign(data, ec.ECDSA(S2)), data, ec.ECDSA(S2))
    show("point", a.public_key().public_bytes, s.Encoding.X962, s.PublicFormat.CompressedPoint)
    print(ec.EllipticCurvePublicKey.from_encoded_point(C(), b.public_key().public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)) == b.public_key(), a.private_numbers().private_value, a.private_numbers().public_numbers)
show("off", ec.EllipticCurvePublicNumbers(1, 1, ec.SECP256R1()).public_key)
show("zero", ec.derive_private_key, 0, ec.SECP256R1())
k = ec.derive_private_key(5, ec.SECP256R1())

# Keys that are octets
e1, e4, x1, x4 = ed25519.Ed25519PrivateKey.from_private_bytes(key[:32]), ed448.Ed448PrivateKey.from_private_bytes(key[:57]), x25519.X25519PrivateKey.from_private_bytes(key[:32]), x448.X448PrivateKey.from_private_bytes(key[:56])
for x in (e1, e4):
    show("sign", x.sign, data)
    show("verify", x.public_key().verify, x.sign(data), data)
    show("verify", x.public_key().verify, x.sign(data), b"other")
for x, X in ((x1, x25519.X25519PrivateKey), (x4, x448.X448PrivateKey)):
    show("exchange", x.exchange, X.from_private_bytes(x.private_bytes_raw()[::-1]).public_key())
show("size", ed25519.Ed25519PublicKey.from_public_bytes, b"short")

# Older ones
P = (1 << 1023) + 1155
g = dh.DHParameterNumbers(int("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381FFFFFFFFFFFFFFFF", 16), 2)
a, b = (dh.DHPrivateNumbers(x, dh.DHPublicNumbers(pow(2, x, g.p), g)).private_key() for x in (3 ** 200, 5 ** 150))
show("dh", a.exchange, b.public_key())
show("dh", b.exchange, a.public_key())
show("dsa", dsa.DSAParameterNumbers(P, 7, 2).parameters)

# Files
for x in (r, k, e1, e4, x1, x4, a):
    z = x.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption())
    print(z.decode(), x.public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo).decode())
    y = s.load_pem_private_key(z, None)
    print(type(y).__name__, y.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()) == z, s.load_der_public_key(x.public_key().public_bytes(s.Encoding.DER, s.PublicFormat.SubjectPublicKeyInfo)) == y.public_key())
    c = x.private_bytes(s.Encoding.DER, s.PrivateFormat.PKCS8, s.BestAvailableEncryption(b"password"))
    print(s.load_der_private_key(c, b"password").private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()) == z)
    show("no password", s.load_der_private_key, c, None)
    show("password", s.load_pem_private_key, z, b"password")
for x in (r, k):
    print(x.private_bytes(s.Encoding.PEM, s.PrivateFormat.TraditionalOpenSSL, s.NoEncryption()).decode())
    c = x.private_bytes(s.Encoding.PEM, s.PrivateFormat.TraditionalOpenSSL, s.BestAvailableEncryption(b"password"))
    print(c.splitlines()[:2], s.load_pem_private_key(c, b"password").private_numbers() == x.private_numbers())
for x in (r, k, e1):
    show("ssh", x.public_key().public_bytes, s.Encoding.OpenSSH, s.PublicFormat.OpenSSH)
    c = x.private_bytes(s.Encoding.PEM, s.PrivateFormat.OpenSSH, s.NoEncryption())
    print(s.load_ssh_private_key(c, None).public_key() == x.public_key())
z = k.private_bytes(s.Encoding.DER, s.PrivateFormat.PKCS8, s.NoEncryption())
for x in (b"", z[:-1], z + b"\0", b"\x30\x80", z[:3] + b"\x09" + z[4:], b"\x30\x03\x02\x01\x00"):
    show("bad", s.load_der_private_key, x, None)
    show("bad", s.load_der_public_key, x)
for x in ("", "-----BEGIN PRIVATE KEY-----\nAAA\n-----END PRIVATE KEY-----", "-----BEGIN A-----\nAAAA\n-----END B-----", "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----", "-----BEGIN EC PRIVATE KEY-----\nAAAA\n-----END EC PRIVATE KEY-----"):
    show("bad", s.load_pem_private_key, x.encode(), None)
    show("bad", s.load_pem_public_key, x.encode())
show("signature", utils.decode_dss_signature, utils.encode_dss_signature(5, 1 << 200))
show("signature", utils.decode_dss_signature, b"\x30\x00")

# Certificates
import datetime
import ipaddress

from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs7, pkcs12
from cryptography.x509 import ocsp, verification
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

day, now = datetime.timedelta(1), datetime.datetime(2030, 1, 1, tzinfo=datetime.timezone.utc)
name = lambda n: x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "IT"), x509.NameAttribute(NameOID.COMMON_NAME, n)])


def certify(who, public, maker, secret, number, ca, *extensions, h=hashes.SHA256()):
    b = x509.CertificateBuilder(maker, who, public, number, now - 9 * day, now + 9 * day).add_extension(x509.BasicConstraints(ca, None), True)
    for e in (x509.SubjectKeyIdentifier.from_public_key(public), x509.AuthorityKeyIdentifier.from_issuer_public_key(secret.public_key()), *extensions):
        b = b.add_extension(e, isinstance(e, x509.KeyUsage))
    return b.sign(secret, h)


usage = lambda ca: x509.KeyUsage(not ca, False, False, False, False, ca, ca, False, False)
root = certify(name("Root"), r.public_key(), name("Root"), r, 1, True, usage(True))
names = x509.SubjectAlternativeName([x509.DNSName("example.com"), x509.DNSName("*.example.org"), x509.IPAddress(ipaddress.ip_address("127.0.0.1")), x509.RFC822Name("a@example.com"), x509.DirectoryName(name("x"))])
leaf = certify(name("Città"), k.public_key(), name("Root"), r, 77, False, usage(False), names, x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), x509.CertificatePolicies([x509.PolicyInformation(x509.ObjectIdentifier("1.2.3"), ["http://example.com", x509.UserNotice(None, "note")])]))
own = certify(name("Ed"), e1.public_key(), name("Ed"), e1, 5, False, h=None)
rsa_leaf = certify(name("Mail"), r.public_key(), name("Root"), r, 78, False)
for c in (root, leaf, own):
    print(c.public_bytes(s.Encoding.PEM).decode() if c is not leaf else c.tbs_certificate_bytes.hex(), c.subject.rfc4514_string(), c.issuer, c.serial_number, c.not_valid_after_utc, c.version, c.signature_algorithm_oid, c.signature_hash_algorithm and c.signature_hash_algorithm.name)
    c = x509.load_pem_x509_certificate(c.public_bytes(s.Encoding.PEM))
    for e in c.extensions:
        print(e)
    show("issued", c.verify_directly_issued_by, root)
show("missing", root.extensions.get_extension_for_class, x509.SubjectAlternativeName)
show("bad", x509.load_der_x509_certificate, leaf.public_bytes(s.Encoding.DER)[:-1])
show("bad", x509.load_pem_x509_certificate, b"nothing")
q = x509.CertificateSigningRequestBuilder().subject_name(name("Request")).add_extension(names, False).add_attribute(x509.oid.AttributeOID.CHALLENGE_PASSWORD, b"secret").sign(r, hashes.SHA256())
print(q.public_bytes(s.Encoding.PEM).decode(), q.is_signature_valid, q.extensions, q.attributes)
gone = x509.RevokedCertificateBuilder(77, now - day, [x509.Extension(x509.CRLReason.oid, False, x509.CRLReason(x509.ReasonFlags.key_compromise))]).build()
crl = x509.CertificateRevocationListBuilder(name("Root"), now, now + day, [x509.Extension(x509.CRLNumber.oid, False, x509.CRLNumber(3))], [gone]).sign(r, hashes.SHA256())
print(crl.public_bytes(s.Encoding.PEM).decode(), len(crl), [(x.serial_number, x.revocation_date_utc, list(x.extensions)) for x in crl], crl.get_revoked_certificate_by_serial_number(1), crl.is_signature_valid(r.public_key()), crl.is_signature_valid(k.public_key()))

# Whether to trust them
check = verification.PolicyBuilder().store(verification.Store([root]))
for host in (x509.DNSName("example.com"), x509.DNSName("www.example.org"), x509.DNSName("example.net"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))):
    for t in (now, now + 30 * day):
        show("chain", lambda: [c.serial_number for c in check.time(t).build_server_verifier(host).verify(leaf, [])])
show("client", lambda: check.time(now).build_client_verifier().verify(leaf, []))

# Whether they still hold
ask = ocsp.OCSPRequestBuilder().add_certificate(leaf, root, hashes.SHA1()).add_extension(x509.OCSPNonce(b"nonce"), False).build()
print(ask.public_bytes(s.Encoding.DER).hex(), ask.serial_number, ask.issuer_key_hash.hex(), ask.extensions)
z = ocsp.OCSPResponseBuilder().add_response(leaf, root, hashes.SHA256(), ocsp.OCSPCertStatus.REVOKED, now, now + day, now - day, x509.ReasonFlags.superseded).responder_id(ocsp.OCSPResponderEncoding.NAME, root).sign(r, hashes.SHA256())
z = ocsp.load_der_ocsp_response(z.public_bytes(s.Encoding.DER))
print(z.response_status, z.certificate_status, z.revocation_time_utc, z.revocation_reason, z.this_update_utc, z.serial_number, z.responder_name, z.issuer_name_hash.hex())
print(ocsp.OCSPResponseBuilder.build_unsuccessful(ocsp.OCSPResponseStatus.TRY_LATER).public_bytes(s.Encoding.DER))

# Keys and certificates in a file, signed and encrypted messages
for how in (s.NoEncryption(), s.BestAvailableEncryption(b"password"), s.PrivateFormat.PKCS12.encryption_builder().kdf_rounds(50).key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC).hmac_hash(hashes.SHA1()).build(b"password")):
    z = pkcs12.serialize_key_and_certificates("è".encode(), k, leaf, [root, pkcs12.PKCS12Certificate(own, b"own")], how)
    show("wrong", pkcs12.load_pkcs12, z, b"wrong")
    z = pkcs12.load_pkcs12(z, None if isinstance(how, s.NoEncryption) else b"password")
    print(z.key.private_numbers() == k.private_numbers(), z.cert, z.additional_certs)
show("bad", pkcs12.load_key_and_certificates, b"nothing", None)
print(pkcs7.serialize_certificates([root, leaf], s.Encoding.DER).hex() == pkcs7.serialize_certificates([leaf, root], s.Encoding.DER).hex(), pkcs7.load_pem_pkcs7_certificates(pkcs7.serialize_certificates([own], s.Encoding.PEM)) == [own])
z = pkcs7.PKCS7SignatureBuilder().set_data(b"one\ntwo\n").add_signer(root, r, hashes.SHA256())
print(z.sign(s.Encoding.PEM, [pkcs7.PKCS7Options.NoAttributes]).decode(), z.sign(s.Encoding.SMIME, [pkcs7.PKCS7Options.DetachedSignature, pkcs7.PKCS7Options.NoAttributes]).count(b"\n"))
z = pkcs7.PKCS7EnvelopeBuilder().set_data(b"a message\n").add_recipient(rsa_leaf).encrypt(s.Encoding.SMIME, [pkcs7.PKCS7Options.Text])
print(pkcs7.pkcs7_decrypt_smime(z, rsa_leaf, r, [pkcs7.PKCS7Options.Text]))
show("other", pkcs7.pkcs7_decrypt_smime, z, root, r, [])

# Encryption to a public key, and of messages in chunks
from cryptography.cobblestone import Cobblestone128Decryptor, Cobblestone128Encryptor
from cryptography.hazmat.primitives.hpke import AEAD, KDF, KEM, Suite

for kem, x in ((KEM.X25519, x1), (KEM.P256, ec.derive_private_key(9, ec.SECP256R1()))):
    for kdf in (KDF.HKDF_SHA256, KDF.HKDF_SHA512):
        u = Suite(kem, kdf, AEAD.AES_128_GCM)
        z = u.encrypt(b"to a key", x.public_key(), b"info")
        print(len(z), u.decrypt(z, x, b"info"))
        show("info", u.decrypt, z, x, b"other")
z = Cobblestone128Encryptor(key[:16], b"context")
z = z.update(data * 200) + z.finalize()
u = Cobblestone128Decryptor(key[:16], b"context")
print(len(z), u.update(z) + u.finalize() == data * 200)
show("changed", Cobblestone128Decryptor(key[:16], b"context").update, z[:9000] + b"x" + z[9001:])
show("overlap", lambda: aead.AESGCM(key[:16]).encrypt_into(iv[:12], memoryview(room := bytearray(40))[:24], None, room))
