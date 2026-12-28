# Library functions that want bytes, and the limits of struct.
import binascii, base64, hashlib, hmac, operator, struct, zlib


def show(name, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = f"{type(e).__name__}: {e}"
    print(name, "->", r)
def kind(name, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = type(e).__name__
    print(name, "->", r)


kind("digest", hmac.compare_digest, 5, 5); kind("digest", hmac.compare_digest, b"a", bytearray(b"a")); kind("digest", hmac.compare_digest, [1], [1]); kind("digest", hmac.compare_digest, "é", "é"); kind("digest", hmac.compare_digest, "a", b"a")
kind("pbkdf2", hashlib.pbkdf2_hmac, "sha256", 5, b"s", 1); kind("pbkdf2", hashlib.pbkdf2_hmac, "sha256", "a", b"s", 1); kind("pbkdf2", hashlib.pbkdf2_hmac, "sha256", b"p", 8, 1); kind("pbkdf2", hashlib.pbkdf2_hmac, "zz", b"p", b"s", 1); kind("scrypt", hashlib.scrypt, b"p", salt=3, n=2, r=1, p=1); kind("scrypt", hashlib.scrypt, 4, salt=b"", n=2, r=1, p=1)
kind("blake key", hashlib.blake2b, b"", key=3); kind("blake salt", hashlib.blake2b, b"", salt="a"); kind("sha", hashlib.sha256, 5); kind("sha", hashlib.sha256, "a"); kind("sha none", hashlib.sha256, None); kind("sha list", hashlib.sha256, []); kind("new", hashlib.new, "sha256", b"", foo=1); kind("new", hashlib.new, 5)
kind("shake", hashlib.shake_128(b"").digest, 4)
for f in (binascii.hexlify, binascii.unhexlify, binascii.crc32, binascii.b2a_base64, binascii.a2b_base64, base64.b64encode, base64.b64decode, zlib.crc32, zlib.compress, zlib.adler32): kind(f.__name__, f, 5); kind(f.__name__, f, "ab"); kind(f.__name__, f, [1, 2])
kind("hexlify", binascii.hexlify, b"abcd", ":"); kind("hexlify", binascii.hexlify, b"abcde", "-", 2); show("unhex", binascii.unhexlify, b"abc"); show("unhex", binascii.unhexlify, b"zz"); kind("unhex", binascii.unhexlify, " ab"); kind("unhex", binascii.unhexlify, "é1")
for s in (b"YQ", b"YQ=", b"YQ==", b"YWI=", b"Y", b"", b"=", b"YQ==YQ==", b"Y Q = =", b"YQ=a=", b"@YQ==", b"YWJj\n", b"YWJj====", b"YQ==\n\n"):
    show(f"a2b {s}", binascii.a2b_base64, s); show(f"strict {s}", binascii.a2b_base64, s, strict_mode=True)
kind("validate", base64.b64decode, b"Y@Q==", validate=True); kind("b32", base64.b32decode, b"ME======"); kind("b32", base64.b32decode, b"M1======"); kind("b85", base64.b85decode, b"VPaz"); kind("altchars", base64.b64encode, b"\xfb\xff", b"-_"); kind("altchars", base64.b64encode, b"a", b"-")
kind("newline", binascii.b2a_base64, b"a", newline=False); kind("qp", binascii.b2a_qp, b"a=\xe9 \n"); kind("qp", binascii.a2b_qp, b"a=3D=E9=\nb"); kind("crc", binascii.crc32, b"a", -1); kind("crc_hqx", binascii.crc_hqx, b"abc", 0)

# struct
print(struct.calcsize("99999999999B"), struct.calcsize("100000000000x"), struct.calcsize("3s2h"), struct.calcsize("0i"), struct.calcsize("b0i")); kind("huge", struct.calcsize, "9999999999999999999999B"); kind("huge", struct.calcsize, "9999999999999999q"); kind("pack huge", struct.pack, "99999999999B", 1); kind("unpack huge", struct.unpack, "99999999999B", b"1"); kind("count", struct.calcsize, "5"); kind("char", struct.calcsize, "z")
kind("5s", struct.pack, "5s", 5); kind("5s", struct.pack, "5s", "abc"); kind("5s", struct.pack, "5s", bytearray(b"abc")); kind("5s", struct.pack, "5s", [1]); kind("p", struct.pack, "5p", 3); kind("p", struct.pack, "5p", b"abcdefgh"); kind("c", struct.pack, "c", b"ab"); kind("c", struct.pack, "c", 5); kind("c", struct.pack, "c", b"a")
kind("f", struct.pack, "f", "1"); kind("f", struct.pack, "f", 1e300); kind("e", struct.pack, "e", 1e6); kind("e", struct.pack, "<e", 0.1); kind("e", struct.pack, "<e", 65519.0); kind("e", struct.pack, "<e", 5.96e-8); kind("e", struct.unpack, "<e", b"\x01\x00"); kind("d", struct.pack, "<d", 1); kind("i", struct.pack, "i", 1.5); kind("i", struct.pack, "i", 2 ** 31); kind("b", struct.pack, "b", -129); kind("Q", struct.pack, "Q", -1); kind("Q", struct.pack, "<Q", 2 ** 64 - 1); kind("?", struct.pack, "?", [])
b = bytearray(b"abcdef")
for off in (0, 4, 5, 6, 7, -1, -2, -6, -7): show(f"into {off}", struct.pack_into, "<H", b, off, 65); print(b)
kind("into bytes", struct.pack_into, "<H", b"abc", 0, 1); kind("into list", struct.pack_into, "<H", [1, 2, 3], 0, 1); m = memoryview(b)[2:4]; kind("into view", struct.pack_into, "<H", m, 0, 0x4142); print(b); kind("into view", struct.pack_into, "<H", m, 1, 1)
kind("from", struct.unpack_from, "<H", b, 5); kind("from", struct.unpack_from, "<H", b, -2); kind("from", struct.unpack_from, "<H", b, -9); kind("iter", lambda: list(struct.iter_unpack("<H", b))); kind("iter", struct.iter_unpack, "<H", b"abc"); kind("iter", struct.iter_unpack, "", b""); s = struct.Struct("<2h"); kind("S", s.pack, 1); print(s.size, s.format, s.pack(1, -2), s.unpack(b"\1\0\2\0"))

# operator
for f, a in ((operator.index, (1.5,)), (operator.index, (True,)), (operator.index, ("a",)), (operator.concat, (1, 2)), (operator.concat, ([1], [2])), (operator.abs, (-3 + 4j,)), (operator.abs, ("a",)), (operator.abs, (-2,)), (operator.length_hint, (iter([1, 2]),)), (operator.length_hint, (5, 7)), (operator.length_hint, (5, "a")), (operator.iconcat, (1, 2)), (operator.countOf, ([1, 1.0, 2], 1)), (operator.indexOf, ([1], 5)), (operator.itemgetter(1), ("ab",)), (operator.attrgetter("real", "imag"), (5,)), (operator.attrgetter("a.b"), (5,)), (operator.methodcaller("upper"), ("a",))): kind(getattr(f, "__name__", repr(f)), f, *a)
kind("attrgetter", operator.attrgetter, 5); kind("itemgetter", operator.itemgetter); print(operator.__add__(1, 2), operator.__getitem__([5], 0), operator.__index__(3), repr(operator.attrgetter("a", "b")), repr(operator.methodcaller("x", 1, k=2)))
try: hashlib.shake_128(b"").digest(2 ** 62)
except Exception: print("too long")
