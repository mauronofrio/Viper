import hashlib
import hmac
import io

data = bytes(range(256)) * 37
for n in ("md5", "sha1", "sha224", "sha256", "sha384", "sha512", "sha3_224", "sha3_256", "sha3_384", "sha3_512", "blake2b", "blake2s"):
    h = hashlib.new(n)
    out = [h.hexdigest()]
    i = 0
    for k in (1, 54, 55, 56, 63, 64, 65, 111, 112, 127, 128, 129, 143, 144, 200, 3000):     # pieces around the block sizes
        h.update(data[i:i + k])
        i += k
        out.append(h.hexdigest()[:8])
    print(n, h.name, h.digest_size, h.block_size, *out, getattr(hashlib, n)(data[:i]).digest() == h.digest())
    for k in (54, 55, 56, 63, 64, 71, 72, 103, 104, 111, 112, 119, 120, 127, 128, 135, 136, 143, 144, 256):
        print(getattr(hashlib, n)(data[:k]).hexdigest()[-6:], end=" ")
    print()
for n in ("shake_128", "shake_256"):
    h = getattr(hashlib, n)(b"abc")
    print(h.name, h.digest_size, h.block_size, h.hexdigest(5), h.digest(0), h.hexdigest(400)[-10:])
c = h.copy()
c.update(b"d")
print(c.hexdigest(4) != h.hexdigest(4), sorted(hashlib.algorithms_guaranteed), hashlib.algorithms_guaranteed <= hashlib.algorithms_available)
print(hashlib.blake2b(b"x", digest_size=10, key=b"key", salt=b"salt", person=b"me").hexdigest(), hashlib.blake2s(b"x" * 100, digest_size=5, key=b"k" * 32).hexdigest())
print(hashlib.blake2b(b"t", fanout=2, depth=2, leaf_size=4096, node_offset=1, node_depth=0, inner_size=64, last_node=True).hexdigest()[:20], hashlib.blake2s(b"t", node_offset=2 ** 40, last_node=True).hexdigest()[:20])
print(hashlib.blake2b.SALT_SIZE, hashlib.blake2b.PERSON_SIZE, hashlib.blake2b.MAX_KEY_SIZE, hashlib.blake2b.MAX_DIGEST_SIZE, hashlib.blake2s.MAX_KEY_SIZE)
for bad in (lambda: hashlib.blake2b(digest_size=65), lambda: hashlib.blake2b(key=b"k" * 65), lambda: hashlib.blake2s(salt=b"s" * 9), lambda: hashlib.new("nope"), lambda: hashlib.md5("text"), lambda: hashlib.sha256().update("s"), lambda: hashlib.sha256(5), lambda: hashlib.blake2b("s")):
    try:
        bad()
    except (ValueError, TypeError, OverflowError) as e:
        print(type(e).__name__, str(e)[:60])
print(hashlib.pbkdf2_hmac("sha256", b"pw", b"salt", 1000).hex(), hashlib.pbkdf2_hmac("sha1", b"pw", b"salt", 3, 50).hex(), hashlib.pbkdf2_hmac("sha512", b"p" * 200, b"s", 2, dklen=10).hex())
print(hashlib.scrypt(b"pw", salt=b"salt", n=16, r=8, p=1).hex()[:40], hashlib.scrypt(b"", salt=b"", n=16, r=1, p=1, dklen=64).hex())
print(hashlib.file_digest(io.BytesIO(data), "sha256").hexdigest() == hashlib.sha256(data).hexdigest(), hashlib.sha256(bytearray(b"a")).hexdigest() == hashlib.sha256(memoryview(b"a")).hexdigest())
print(hmac.new(b"k" * 200, b"m", "sha3_256").hexdigest(), hmac.digest(b"k", b"m", "sha512").hex()[:20], hmac.new(b"k", digestmod=hashlib.blake2s).hexdigest())
print(repr(hashlib.sha256())[:28])
