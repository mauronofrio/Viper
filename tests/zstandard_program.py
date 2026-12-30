"""zstandard: compression at once, in pieces, through files, with dictionaries."""
import zstandard as z, io
def show(f, *a, **k):
    try: r = f(*a, **k); print(r)
    except Exception as e: print(type(e).__module__, type(e).__name__, e)
d = b"viper zstd " * 3000
print(z.__version__, z.backend, z.ZSTD_VERSION, z.MAX_COMPRESSION_LEVEL)
c = z.ZstdCompressor(level=5).compress(d); print(len(c), z.ZstdDecompressor().decompress(c) == d, z.compress(b"a"), z.decompress(z.compress(d)) == d)
p = z.get_frame_parameters(c); print(p.content_size, p.window_size, p.dict_id, p.has_checksum, z.frame_header_size(c), z.frame_content_size(c), z.estimate_decompression_context_size() > 0)
k = z.ZstdCompressor(level=3, write_checksum=True, write_content_size=False, threads=0).compressobj(); q = k.compress(d) + k.flush(z.COMPRESSOBJ_FLUSH_BLOCK) + k.compress(b"end") + k.flush(); u = z.ZstdDecompressor().decompressobj(); print(u.decompress(q) == d + b"end", u.eof, u.unused_data, z.get_frame_parameters(q).has_checksum)
o = io.BytesIO(); print(z.ZstdCompressor().copy_stream(io.BytesIO(d), o)[0], z.ZstdDecompressor().stream_reader(o.getvalue()).read() == d, b"".join(z.ZstdDecompressor().read_to_iter(io.BytesIO(o.getvalue()), read_size=17)) == d)
with z.ZstdCompressor().stream_reader(io.BytesIO(d)) as r: x = b"".join(iter(lambda: r.read(100), b""))
print(z.decompress(x, max_output_size=len(d)) == d); b = io.BytesIO()
with z.ZstdCompressor().stream_writer(b, closefd=False) as w: print(w.write(d), w.flush(z.FLUSH_FRAME) >= 0, w.tell() > 0)
print(z.ZstdDecompressor().stream_reader(io.BytesIO(b.getvalue())).read(20), b"".join(z.ZstdCompressor().read_to_iter(d)) != b"", [len(x) for x in z.ZstdCompressor().chunker(chunk_size=50).compress(d)])
s = [(b"sample %d " % i) * 20 + bytes(range(i % 200)) for i in range(400)]; D = z.train_dictionary(2048, s); print(len(D), D.dict_id() != 0, D.k, D.d, len(D.as_bytes())); e = z.ZstdCompressor(dict_data=D).compress(s[3]); print(z.ZstdDecompressor(dict_data=D).decompress(e) == s[3], z.get_frame_parameters(e).dict_id == D.dict_id())
P = z.ZstdCompressionParameters.from_level(7, window_log=20); print(P.compression_level, P.window_log, P.strategy, P.hash_log, P.estimated_compression_context_size() > 0); print(z.ZstdDecompressor().decompress(z.ZstdCompressor(compression_params=P).compress(d)) == d)
show(z.ZstdDecompressor().decompress, b"not zstd"); show(z.ZstdCompressor, level=99); show(z.ZstdCompressor().compress, "str"); show(z.ZstdDecompressor().decompress, q); show(z.frame_content_size, b"")
g = z.ZstdCompressor().multi_compress_to_buffer([d, b"b"]) if hasattr(z.ZstdCompressor(), "multi_compress_to_buffer") else None; print(g and (len(g), g.size() > 0, g[1].tobytes() != b"")); w = z.BufferWithSegments(b"abcdef", __import__("struct").pack("=QQQQ", 0, 2, 2, 4)); print(len(w), w[1].tobytes(), w.size, bytes(w[0]))
with z.open(io.BytesIO(o.getvalue()), "rt") as f: print(f.read(11))
