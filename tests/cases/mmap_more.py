import mmap, os, sys, tempfile
def show(f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: print(type(e).__name__, e); return
    print(repr(r)[:200])
def put(x): x[0] = 1
m = mmap.mmap(-1, 16); v = memoryview(m); m[0:3] = b"abc"; print(bytes(v[:4]), v.readonly, len(v), v.format); v[1] = 90; print(m[:4]); v[4:6] = b"xy"; print(m[:8]); show(m.close); show(m.resize, 32); v.release(); print(m.closed)
with memoryview(m) as w: w[0] = 1; print(m[0])
x = bytearray(m); x[0] = 9; print(m[0], bytes(m[:3])); m.close(); show(lambda: memoryview(m)); show(lambda: m[0]); show(len, m)
if sys.platform == "win32":
    a, b, c = mmap.mmap(-1, 32, tagname="viper-test-a"), mmap.mmap(-1, 32, tagname="viper-test-a"), mmap.mmap(-1, 32, "viper-test-b")
    a[:5] = b"share"; print(b[:5], c[:5]); b.write(b"SH"); print(a[:5]); a.close(); b.close(); c.close(); show(mmap.mmap, -1, 4, tagname=5); show(mmap.mmap, -1, 4, tagname="a\0b"); show(mmap.mmap, -1, 4, tagname=None)
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "f"); open(p, "wb").write(b"0123456789")
    with open(p, "r+b") as f:
        m = mmap.mmap(f.fileno(), 0); v = memoryview(m)[2:5]; v[0] = 65; print(bytes(v), m[:]); m.flush(); print(open(p, "rb").read()); show(m.close); v.release(); m.resize(20) if sys.platform == "win32" else None; m[0] = 66; m.close()
        r = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ); v = memoryview(r); print(v.readonly); show(put, v); show(r.__setitem__, 0, 1); v.release(); r.close()
        k = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY); v = memoryview(k); v[0] = 67; print(k[0], open(p, "rb").read(1)); v.release(); k.close()
    with open(p, "rb") as f: m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    print(m.size(), m[:3]); m.close(); os.remove(p); print(os.path.exists(p))
