# The hashes that CPython's hashlib takes from OpenSSL: they have no function of their own
import hashlib
import hmac

data = bytes(range(256)) * 5
for name in ("ripemd160", "sm3", "sha512_224", "sha512_256", "md5-sha1"):
    print(name, name in hashlib.algorithms_available, name in hashlib.algorithms_guaranteed)
    h = hashlib.new(name)
    print(h.name, h.digest_size, h.block_size, h.hexdigest())
    print(hashlib.new(name, b"abc").hexdigest())
    all_sizes = hashlib.sha256()
    for n in range(300):                                  # every way the end can fall in a block
        all_sizes.update(hashlib.new(name, data[:n]).digest())
    print(all_sizes.hexdigest())
    for i in range(0, len(data), 77):
        h.update(data[i:i + 77])
    c = h.copy()
    c.update(b"more")
    print(h.hexdigest(), c.hexdigest(), h.digest() == hashlib.new(name, data).digest())
    print(hmac.new(b"key", data, name).hexdigest(), hmac.new(b"k" * 200, data, name).hexdigest(), hmac.digest(b"key", b"abc", name).hex())
    if name != "md5-sha1":
        print(hashlib.pbkdf2_hmac(name, b"password", b"salt", 10, 50).hex())
for name in ("SHA512-224", "sha512-256", "RIPEMD160", "RIPEMD-160", "ripemd", "rmd160", "SM3", "MD5-SHA1", "SHA-256", "SHA2-256", "SHA2-512/256", "SHA512/256", "sha512_225", "md4x", ""):
    try:
        print(name, hashlib.new(name, b"x").hexdigest())
    except ValueError as e:
        print(name, type(e).__name__, e)
