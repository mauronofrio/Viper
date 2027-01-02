# backports.zstd: one-shot and streaming (de)compression, parameters, dictionaries, files, tar and zip; wrong calls
import os, tempfile; folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); os.chdir(folder.name)
import io, os, threading, random
from backports import zstd
from backports.zstd import _zstd as z
def t(f, *a, **k):
    try: print("  ok", f(*a, **k))
    except Exception as e: print("  ", type(e).__name__, e)
D = b"some data to press, some data to press " * 500; c = zstd.compress(D); print(zstd.zstd_version, len(c), zstd.decompress(c) == D, zstd.get_frame_info(c), zstd.get_frame_size(c + b"x") == len(c))
print(zstd.CompressionParameter.compression_level.bounds(), len(zstd.compress(D, 19)), zstd.decompress(zstd.compress(D, options={zstd.CompressionParameter.checksum_flag: True, zstd.CompressionParameter.nb_workers: 2})) == D)
k = zstd.ZstdCompressor(level=5); o = k.compress(D[:100]) + k.compress(D[100:200], k.FLUSH_BLOCK) + k.compress(D[200:]) + k.flush(); print(k.last_mode); d = zstd.ZstdDecompressor(); print(b"".join(d.decompress(o[i:i + 7]) for i in range(0, len(o), 7)) == D, d.eof, d.needs_input, d.unused_data); t(d.decompress, b"more")
d = zstd.ZstdDecompressor(); print(len(d.decompress(o + b"tail", max_length=10)), d.needs_input, len(d.decompress(b"")), d.eof, d.unused_data)
R = random.Random(1); samples = [b"".join(R.choice([b"alpha", b"beta", b"gamma", b"delta", b"{}", b"id"]) + bytes([R.randrange(48, 57)]) for _ in range(60)) for _ in range(300)]; di = zstd.train_dict(samples, 2000); print(len(di.dict_content), di.dict_id != 0, zstd.decompress(zstd.compress(samples[0], zstd_dict=di), zstd_dict=di) == samples[0], len(di)); t(zstd.decompress, zstd.compress(samples[0], zstd_dict=di)); f = zstd.finalize_dict(di, samples, 4000, 3); print(type(f).__name__, zstd.decompress(zstd.compress(D, zstd_dict=f.as_digested_dict), zstd_dict=f) == D)
b = io.BytesIO()
with zstd.open(b, "wt", encoding="utf8") as h: h.write("riga è\n" * 3)
b.seek(0); print(zstd.open(b, "rt", encoding="utf8").readlines())
with zstd.ZstdFile("x.zst", "wb") as h: h.write(D)
with zstd.ZstdFile("x.zst") as h: print(h.read(5), h.seek(39), h.read(4), h.tell(), h.peek(3)[:3])
from backports.zstd import tarfile, zipfile
with tarfile.open("x.tar.zst", "w:zst") as h: i = tarfile.TarInfo("n"); i.size = 3; h.addfile(i, io.BytesIO(b"abc"))
with tarfile.open("x.tar.zst") as h: print(h.getnames(), h.extractfile("n").read())
with zipfile.ZipFile("x.zip", "w", zipfile.ZIP_ZSTANDARD) as h: h.writestr("a", D)
with zipfile.ZipFile("x.zip") as h: print(h.read("a") == D, h.infolist()[0].compress_type)
k = zstd.ZstdCompressor(); out = []; ts = [threading.Thread(target=lambda: [out.append(k.compress(D)) for _ in range(20)]) for _ in range(4)]; [x.start() for x in ts]; [x.join() for x in ts]; out.append(k.flush()); n = 0
print(sum(map(len, out)) > 0)
t(z.get_param_bounds, 1, 2, 3); t(z.get_param_bounds, 1); t(z.get_param_bounds); t(z.get_param_bounds, 1, x=2); t(z.get_frame_size); t(z.get_frame_size, b"", b""); t(z.get_frame_size, 1); t(z.ZstdCompressor, 1, 2, 3, 4); t(z.ZstdCompressor, lev=1)
c = z.ZstdCompressor(); t(c.compress); t(c.compress, b"", 1, 2); t(c.compress, mode=1); t(c.compress, b"", data=b""); t(c.compress, b"", mode=77); t(z.ZstdDict, 1, 2); t(z.ZstdDict, b"1" * 9, is_raw=1, z=2); t(z.ZstdDict, b"1234567"); t(z.ZstdDecompressor, 1, 2, 3); t(z.ZstdDecompressor().decompress, b"", 1, 2); t(z.ZstdDecompressor().decompress, b"not a frame"); t(z.train_dict, 1); t(z.ZstdDict, x=1, y=2, z=3); t(zstd.compress, D, 999); t(zstd.compress, D, options={zstd.CompressionParameter.window_log: 999}); t(zstd.compress, D, options={zstd.DecompressionParameter.window_log_max: 15}); t(zstd.decompress, o[:-3]); t(zstd.compress, "text"); print(zstd.ZstdCompressor(3).set_pledged_input_size(5), zstd.Strategy.btultra2, zstd.CompressionParameter.strategy.bounds())
