"""pycryptodomex: pycryptodome under its other name, whose setup.py is written in another way; for test_packages.py."""
import Crypto.Hash.SHA256                    # both have modules with the same last names
from Cryptodome.Cipher import AES, ChaCha20_Poly1305, PKCS1_OAEP
from Cryptodome.Hash import BLAKE2b, HMAC, SHA3_256, SHA256
from Cryptodome.Protocol.KDF import PBKDF2, scrypt
from Cryptodome.PublicKey import ECC, RSA
from Cryptodome.Signature import eddsa, pkcs1_15
from Cryptodome.Util.Padding import pad, unpad

key, nonce = bytes(range(16)), bytes(range(12))
for mode in AES.MODE_CBC, AES.MODE_CTR, AES.MODE_GCM, AES.MODE_EAX, AES.MODE_OCB:
    more = {"iv": key} if mode == AES.MODE_CBC else {"nonce": nonce[:8]} if mode == AES.MODE_CTR else {"nonce": nonce}
    c = AES.new(key, mode, **more)
    if mode in (AES.MODE_CBC, AES.MODE_CTR):
        data = c.encrypt(pad(b"some text", 16))
        print(data.hex(), unpad(AES.new(key, mode, **more).decrypt(data), 16))
    else:
        c.update(b"head")
        data, tag = c.encrypt_and_digest(b"some text")
        d = AES.new(key, mode, **more).update(b"head")
        print(data.hex(), tag.hex(), d.decrypt_and_verify(data, tag))
c = ChaCha20_Poly1305.new(key=key * 2, nonce=nonce)
print([x.hex() for x in c.encrypt_and_digest(b"abc")])
print(Crypto.Hash.SHA256.new(b"a").hexdigest())
print(SHA3_256.new(b"a").hexdigest(), BLAKE2b.new(digest_bits=128, data=b"a").hexdigest(), HMAC.new(key, b"a", SHA256).hexdigest())
print(PBKDF2("pw", b"salt" * 2, 32, count=10, hmac_hash_module=SHA256).hex(), scrypt("pw", "salt", 16, N=16, r=8, p=1).hex())
rsa = RSA.generate(1024)
print(PKCS1_OAEP.new(rsa).decrypt(PKCS1_OAEP.new(rsa.public_key()).encrypt(b"hello")), pkcs1_15.new(rsa.public_key()).verify(SHA256.new(b"x"), pkcs1_15.new(rsa).sign(SHA256.new(b"x"))))
ed = ECC.construct(curve="Ed25519", seed=bytes(32))
print(eddsa.new(ed, "rfc8032").sign(b"m").hex(), ed.public_key().export_key(format="PEM"))
try:
    AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(b"x", bytes(16))
except ValueError as e:
    print(e)
