from Crypto.Cipher import AES, DES3, ChaCha20_Poly1305, PKCS1_OAEP, Salsa20
from Crypto.Hash import SHA256, SHA3_256, BLAKE2b, HMAC, CMAC, MD5, keccak
from Crypto.Protocol.KDF import PBKDF2, scrypt, HKDF
from Crypto.PublicKey import RSA, ECC
from Crypto.Signature import pkcs1_15, pss, DSS, eddsa
from Crypto.Util.Padding import pad, unpad
from Crypto.Util import number, Counter, strxor
key, iv, d = bytes(range(16)), bytes(16), b"messaggio segreto " * 9
def show(f):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
c = AES.new(key, AES.MODE_CBC, iv).encrypt(pad(d, 16)); print(c.hex(), unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(c), 16) == d)
for m in (AES.MODE_GCM, AES.MODE_EAX, AES.MODE_CCM, AES.MODE_OCB):
    k = AES.new(key, m, nonce=iv[:12]); k.update(b"h"); t = k.encrypt_and_digest(d); k = AES.new(key, m, nonce=iv[:12]); k.update(b"h"); print(m, t[0][:9].hex(), t[1].hex(), k.decrypt_and_verify(*t) == d); show(lambda: AES.new(key, m, nonce=iv[:12]).decrypt_and_verify(t[0], bytes(16)))
print(AES.new(key, AES.MODE_CTR, nonce=b"12345678").encrypt(d).hex()[:40], AES.new(key, AES.MODE_CFB, iv).encrypt(d).hex()[:40], AES.new(key, AES.MODE_ECB).encrypt(key).hex(), DES3.new(bytes(range(24)), DES3.MODE_CBC, bytes(8)).encrypt(bytes(16)).hex(), Salsa20.new(key, nonce=bytes(8)).encrypt(b"abc").hex())
k = ChaCha20_Poly1305.new(key=key * 2, nonce=bytes(12)); print([x.hex()[:30] for x in k.encrypt_and_digest(d)])
print(SHA256.new(d).hexdigest(), SHA3_256.new(d).hexdigest(), BLAKE2b.new(digest_bits=256, data=d).hexdigest(), HMAC.new(key, d, SHA256).hexdigest(), CMAC.new(key, d, AES).hexdigest(), MD5.new(d).hexdigest(), keccak.new(digest_bits=256).update(d).hexdigest())
print(PBKDF2("pw", b"salt", 32, 1000, hmac_hash_module=SHA256).hex(), scrypt("pw", "salt", 32, 1024, 8, 1).hex(), HKDF(key, 32, b"s", SHA256).hex(), strxor.strxor(b"abc", b"xyz"))
r = RSA.construct((3233, 17, 2753, 61, 53)); print(r.n, r.has_private(), number.isPrime(2**127 - 1), number.inverse(3, 11), pow(5, 3, 7))
r = RSA.generate(2048); s = pkcs1_15.new(r).sign(SHA256.new(d)); pkcs1_15.new(r.public_key()).verify(SHA256.new(d), s); show(lambda: pkcs1_15.new(r).verify(SHA256.new(b"x"), s)); e = PKCS1_OAEP.new(r.public_key()).encrypt(b"ciao"); print(PKCS1_OAEP.new(r).decrypt(e), RSA.import_key(r.export_key("PEM", passphrase="p", pkcs=8, protection="scryptAndAES128-CBC"), "p") == r); pss.new(r).verify(SHA256.new(d), pss.new(r).sign(SHA256.new(d)))
for n in ("P-256", "P-521", "Ed25519", "Ed448"):
    q = ECC.generate(curve=n); h = SHA256.new(d) if n[0] == "P" else d; g = DSS.new(q, "fips-186-3") if n[0] == "P" else eddsa.new(q, "rfc8032"); s = g.sign(h); print(n, len(s), g.verify(h, s) in (None, False), ECC.import_key(q.export_key(format="PEM")) == q)
q = ECC.construct(curve="P-256", d=12345); print(q.pointQ.x, q.pointQ.y, (q.pointQ * 3 + q.pointQ).x)
show(lambda: AES.new(b"short", AES.MODE_ECB)); show(lambda: AES.new(key, AES.MODE_CBC, iv).encrypt(b"x")); show(lambda: AES.new(key, AES.MODE_ECB).encrypt("text")); show(lambda: unpad(b"abc", 16)); o = bytearray(16); AES.new(key, AES.MODE_ECB).encrypt(key, output=o); print(o.hex(), AES.new(key, AES.MODE_ECB).encrypt(memoryview(key)).hex())
