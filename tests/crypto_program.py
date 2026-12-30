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
