import zlib, gzip, io
d = b"ciao mondo " * 100
c = zlib.compress(d); print(len(c) < 100, zlib.decompress(c) == d, zlib.crc32(b"abc"), zlib.adler32(b"abc"), zlib.crc32(b"c", zlib.crc32(b"ab")))
o = zlib.compressobj(9, zlib.DEFLATED, -15); r = o.compress(d) + o.flush(); print(zlib.decompress(r, -15) == d, zlib.decompress(r, wbits=-zlib.MAX_WBITS) == d)
u = zlib.decompressobj(); out = b"".join(u.decompress(c[i:i + 7]) for i in range(0, len(c), 7)) + u.flush(); print(out == d, u.eof, u.unused_data)
u = zlib.decompressobj(); print(u.decompress(c + b"extra", 10), len(u.unconsumed_tail) > 0, u.eof); print(len(u.decompress(u.unconsumed_tail)), u.unused_data, u.eof)
g = gzip.compress(d); print(gzip.decompress(g) == d, zlib.decompress(g, 16 + 15) == d, zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(g) == d)
for f in (lambda: zlib.decompress(b"not zlib"), lambda: zlib.decompress(c[:-6]), lambda: zlib.decompress(g[:20], 31)):
    try: f()
    except zlib.error as e: print(e)
with gzip.open("t.gz", "wt", encoding="utf-8") as f: f.write("riga\nè\n")
with gzip.open("t.gz", "rt", encoding="utf-8") as f: print(f.read().split())
print(gzip.GzipFile(fileobj=io.BytesIO(g)).read(5))
