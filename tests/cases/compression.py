import bz2, io, lzma, os, random, shutil, tarfile, tempfile, zipfile
random.seed(1); raw = bytes(random.choice(b"abcdefgh \n") for _ in range(70000)) + b"z" * 300000


def bad(f, *a, **k):
    try: print("no error", f(*a, **k))
    except Exception as e: print(type(e).__module__, type(e).__name__, e)


# bz2
c = bz2.compress(raw); print(len(c), c[:4], bz2.decompress(c) == raw, bz2.compress(b""), bz2.decompress(b""), bz2.decompress(bz2.compress(b"a") + bz2.compress(b"b")))
print([len(bz2.compress(raw, n)) for n in (1, 5, 9)])
for n in (0, 10): bad(bz2.BZ2Compressor, n)
k = bz2.BZ2Compressor(1); s = b"".join(k.compress(raw[i:i + 9999]) for i in range(0, len(raw), 9999)) + k.flush(); print(bz2.decompress(s) == raw); bad(k.compress, b"x"); bad(k.flush)
d = bz2.BZ2Decompressor(); print(d.eof, d.needs_input, d.unused_data); out = b""
for i in range(0, len(c), 100): out += d.decompress(c[i:i + 100])
print(out == raw, d.eof, d.needs_input, d.unused_data); bad(d.decompress, b"x")
d = bz2.BZ2Decompressor(); p = d.decompress(c + b"tail", 1000); print(len(p), d.eof, d.needs_input); n = 1
while not d.eof: p += d.decompress(b"", 50000); n += 1
print(p == raw, n, d.unused_data, d.decompress.__name__)
bad(bz2.BZ2Decompressor().decompress, b"not bz2 at all"); bad(bz2.decompress, c[:50]); bad(bz2.decompress, "text"); bad(bz2.decompress, c[:300] + b"??" + c[302:])

# lzma
x = lzma.compress(raw); print(x[:6], lzma.decompress(x) == raw, len(x) < 40000, lzma.decompress(lzma.compress(b"")), lzma.decompress(x + lzma.compress(b"b"))[-1:])
a = lzma.compress(raw, format=lzma.FORMAT_ALONE); print(a[:5], lzma.decompress(a) == raw, lzma.decompress(a, format=lzma.FORMAT_ALONE) == raw)
F = [{"id": lzma.FILTER_DELTA, "dist": 4}, {"id": lzma.FILTER_LZMA2, "preset": 7 | lzma.PRESET_EXTREME, "dict_size": 1 << 20, "lc": 2, "lp": 1}]
r = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=F); print(lzma.decompress(r, format=lzma.FORMAT_RAW, filters=F) == raw)
r = lzma.compress(raw, filters=F); print(lzma.decompress(r) == raw)
for chk in (lzma.CHECK_NONE, lzma.CHECK_CRC32, lzma.CHECK_CRC64, lzma.CHECK_SHA256):
    d = lzma.LZMADecompressor(); b = d.check; d.decompress(lzma.compress(b"abc", check=chk)); print(b, d.check == chk, d.eof, lzma.is_check_supported(chk))
d = lzma.LZMADecompressor(); p = d.decompress(x + b"tail", 1000); print(len(p), d.eof, d.needs_input)
while not d.eof: p += d.decompress(b"", 50000)
print(p == raw, d.unused_data, d.needs_input); bad(d.decompress, b"x")
k = lzma.LZMACompressor(preset=1); s = k.compress(raw[:5000]) + k.compress(raw[5000:]) + k.flush(); print(lzma.decompress(s) == raw); bad(k.compress, b"x"); bad(k.flush)
bad(lzma.decompress, b"not lzma at all, really"); bad(lzma.decompress, x[:200]); bad(lzma.decompress, x[:200] + b"????" + x[204:]); bad(lzma.decompress, x, memlimit=1000); bad(lzma.decompress, b"")
bad(lzma.LZMACompressor, format=9); bad(lzma.LZMACompressor, format=lzma.FORMAT_RAW); bad(lzma.LZMACompressor, preset=77); bad(lzma.LZMACompressor, preset=1, filters=F)
bad(lzma.LZMACompressor, format=lzma.FORMAT_ALONE, check=lzma.CHECK_CRC32); bad(lzma.LZMACompressor, format=lzma.FORMAT_ALONE, filters=F); bad(lzma.LZMACompressor, filters=[{"dist": 1}]); bad(lzma.LZMACompressor, filters=[{"id": 99}])
bad(lzma.LZMACompressor, filters=[{"id": lzma.FILTER_DELTA, "x": 1}]); bad(lzma.LZMACompressor, filters=[{"id": lzma.FILTER_LZMA2, "x": 1}]); bad(lzma.LZMACompressor, filters=[3]); bad(lzma.LZMACompressor, filters=F[:1])
bad(lzma.LZMADecompressor, format=lzma.FORMAT_RAW); bad(lzma.LZMADecompressor, filters=F); bad(lzma.LZMADecompressor, format=lzma.FORMAT_RAW, filters=F, memlimit=5); bad(lzma.LZMADecompressor, format=9)
print(lzma._encode_filter_properties(F[0]), lzma._encode_filter_properties(F[1]), lzma._decode_filter_properties(lzma.FILTER_LZMA1, b"]\0\0\x80\0"), lzma._decode_filter_properties(lzma.FILTER_LZMA2, b"\x12"), lzma._decode_filter_properties(lzma.FILTER_DELTA, b"\3"))
print(lzma.MF_BT4, lzma.MODE_NORMAL, lzma.PRESET_DEFAULT, lzma.CHECK_ID_MAX, lzma.CHECK_UNKNOWN, lzma.LZMAError.__mro__[1].__name__)

# files and archives
t = tempfile.mkdtemp()
for m, ext in ((bz2, "bz2"), (lzma, "xz")):
    p = os.path.join(t, "f." + ext)
    with m.open(p, "wt", encoding="utf8", newline="\n") as f: f.write("riga è\n" * 5000)
    with m.open(p, "at", encoding="utf8", newline="\n") as f: f.write("fine\n")
    with m.open(p, "rt", encoding="utf8") as f: L = f.readlines(); print(len(L), L[0], L[-1])
    with m.open(p) as f: f.seek(40000); print(f.read(9), f.tell(), f.peek(1)[:1]); f.seek(3); print(f.read(2), f.seekable(), f.readable(), f.writable())
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:" + ext) as T: T.add(p, "in/f")
    b.seek(0)
    with tarfile.open(fileobj=b) as T: print(T.getnames(), T.extractfile("in/f").read() == open(p, "rb").read())
for z in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", z) as Z: Z.writestr("a.txt", raw)
    with zipfile.ZipFile(b) as Z: print(Z.read("a.txt") == raw, Z.getinfo("a.txt").compress_type, Z.testzip())
print([n for n, _ in shutil.get_archive_formats()]); os.mkdir(os.path.join(t, "d")); open(os.path.join(t, "d", "q"), "w").close()
for n in ("bztar", "xztar"): q = shutil.make_archive(os.path.join(t, "arc"), n, os.path.join(t, "d")); print(os.path.basename(q)); shutil.unpack_archive(q, os.path.join(t, n)); print(os.listdir(os.path.join(t, n)))
shutil.rmtree(t)
