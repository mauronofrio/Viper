"""Small packages in C: xxhash, mmh3, ujson, lz4 and brotli."""
import xxhash, mmh3, ujson, lz4.block, lz4.frame, _brotli, brotli
def show(f, *a, **k):
    try: r = f(*a, **k); print(r if not isinstance(r, bytes) or len(r) < 80 else (len(r), r[:20]))
    except Exception as e: print(type(e).__module__, type(e).__name__, e)
d = b"viper " * 1000
print(xxhash.VERSION, xxhash.XXHASH_VERSION, sorted(xxhash.algorithms_available))
for n in ("xxh32", "xxh64", "xxh3_64", "xxh3_128"):
    f = getattr(xxhash, n); h = f(b"abc", seed=7); h.update(b"ciao"); c = h.copy(); c.update(d); print(n, h.hexdigest(), h.intdigest(), c.digest(), h.name, h.digest_size, h.block_size, h.seed, getattr(xxhash, n + "_hexdigest")(d)); h.reset(); print(h.hexdigest())
show(xxhash.xxh32, 3); show(xxhash.xxh64, b"a", seed="x"); show(xxhash.xxh64_intdigest, b"a", 2**64 + 1)
print(mmh3.hash("foo"), mmh3.hash("foo", 42), mmh3.hash("foo", signed=False), mmh3.hash64("foo"), mmh3.hash128("foo", 42), mmh3.hash_bytes("foo"), mmh3.hash_from_buffer(bytearray(d)), mmh3.mmh3_32_digest(b"a"))
h = mmh3.mmh3_x64_128(b"foo", 3); h.update(b"bar"); print(h.digest(), h.sintdigest(), h.uintdigest(), h.stupledigest(), h.name, h.digest_size, h.copy().hexdigest() if hasattr(h, "hexdigest") else ""); show(mmh3.hash, 3); show(mmh3.hash)
x = {"a": [1, 2.5, -3e100, None, True, "è\n\"<😀"], "b": {"c": 2**63, "d": 1e-7}, "n": -2**40, "t": (1, 2)}
print(ujson.__version__, ujson.dumps(x), ujson.dumps(x, ensure_ascii=False, indent=2, sort_keys=True), ujson.loads(ujson.dumps(x)) == {**x, "t": [1, 2]}, ujson.dumps("</a>", escape_forward_slashes=False), ujson.dumps("<a>&", encode_html_chars=True), ujson.dumps({1: 2, None: 3, True: 4}), ujson.dumps(b"a", reject_bytes=False), ujson.dumps(2**200), ujson.dumps([0.1, 1/3, 1e22, 5e-324, 1.0]))
class J:
    def __json__(self): return '{"j": 1}'
class T:
    def toDict(self): return {"t": 1}
print(ujson.dumps([J(), T()]), ujson.dumps({1, }, default=list), ujson.loads(b'[1, "\\u00e8\\ud83d\\ude00", 12345678901234567890, 1.5e3, NaN]'))
for f, a in ((ujson.loads, '{"a": }'), (ujson.loads, '[1,'), (ujson.loads, ''), (ujson.dumps, object), (ujson.dumps, b"\xff"), (ujson.dumps, float("nan")), (ujson.loads, 5)): show(f, a) if a is not object else show(f, float("inf"), allow_nan=False)
import io; o = io.StringIO(); ujson.dump([1], o); print(o.getvalue(), ujson.load(io.StringIO("[2]")))
print(lz4.VERSION, lz4.library_version_string()); c = lz4.block.compress(d); print(len(c), lz4.block.decompress(c) == d, lz4.block.decompress(lz4.block.compress(d, mode="high_compression", compression=9)) == d, len(lz4.block.compress(d, store_size=False)))
show(lz4.block.decompress, b"abcdefgh"); show(lz4.block.decompress, b"\x05\x00\x00\x00zzz"); show(lz4.block.compress, "s")
c = lz4.frame.compress(d, compression_level=3, content_checksum=True); print(len(c), lz4.frame.decompress(c) == d, lz4.frame.get_frame_info(c), lz4.frame.BLOCKSIZE_MAX1MB)
with lz4.frame.LZ4FrameCompressor() as k: q = k.begin() + k.compress(d) + k.flush()
u = lz4.frame.LZ4FrameDecompressor(); print(u.decompress(q + b"tail") == d, u.eof, u.unused_data, u.needs_input); show(lz4.frame.decompress, b"nothing here at all")
b = io.BytesIO(); 
with lz4.frame.open(b, "wb") as f: f.write(d)
print(lz4.frame.open(io.BytesIO(b.getvalue())).read() == d, lz4.block.LZ4BlockError.__name__)
c = brotli.compress(d); print(brotli.__version__, len(c), brotli.decompress(c) == d, brotli.compress(d, mode=brotli.MODE_TEXT, quality=5, lgwin=20) != b"")
k = brotli.Compressor(quality=4); q = k.process(d) + k.flush() + k.process(b"x") + k.finish(); u = brotli.Decompressor(); print(b"".join(u.process(q[i:i + 7]) for i in range(0, len(q), 7)) == d + b"x", u.is_finished()); show(brotli.decompress, b"garbage!"); show(brotli.compress, d, quality=99); show(brotli.compress, 3)
