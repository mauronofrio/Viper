import mmap, os, tempfile, sys


def attempt(f):
    try:
        return f()
    except Exception as e:
        return type(e).__name__, str(e) if not isinstance(e, OSError) else ""


d = tempfile.mkdtemp()
p = os.path.join(d, "data.bin")
with open(p, "wb") as f:
    f.write(b"first line\nsecond line\nthird" + b"." * 5000)
with open(p, "r+b") as f:
    with mmap.mmap(f.fileno(), 0) as m:
        print(len(m), m[:5], m[0], m[-1], m[2:20:3], m.find(b"line"), m.find(b"line", 8), m.rfind(b"line"), m.find(b"zz"), b"second" in m[:30])
        print(m.readline(), m.tell(), m.read(6), m.read_byte(), m.seek(0), m.readline(), m.seek(-3, 2), m.read(), m.read(), m.size())
        m[0:5] = b"FIRST"
        m[6] = ord("L")
        m.seek(6); print(m.read(4), m.write(b"!!"), m.tell(), m.write_byte(33), m[:14])
        m.move(0, 11, 6); print(m[:12], m.flush())
        print(attempt(lambda: m[99999]), attempt(lambda: m.seek(-1)), attempt(lambda: m.__setitem__(slice(0, 2), b"abc")), attempt(lambda: m.seek(6000)))
        print(sum(1 for _ in m), list(m)[:3], bytes(m[:3]), m.closed)
    print(m.closed, attempt(lambda: m[0]), attempt(m.read))
with open(p, "rb") as f:
    print(f.read(20), os.path.getsize(p))
    m = mmap.mmap(f.fileno(), 10, access=mmap.ACCESS_READ)
    print(len(m), m[:], attempt(lambda: m.__setitem__(0, 1)), attempt(lambda: m.write(b"x")))
    m.close()
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)
    m[0:3] = b"abc"; print(m[:6]); m.close()
    f.seek(0); print(f.read(6))
    print(attempt(lambda: mmap.mmap(f.fileno(), 10, offset=3, access=mmap.ACCESS_READ))[0] in ("OSError", "ValueError"), attempt(lambda: mmap.mmap(f.fileno(), -1)), mmap.ALLOCATIONGRANULARITY >= mmap.PAGESIZE)
a = mmap.mmap(-1, 100)
a.write(b"anonymous"); a.seek(0); print(a.read(9), len(a), a[50]); a.close()
open(os.path.join(d, "empty"), "wb").close()
with open(os.path.join(d, "empty"), "rb") as f:
    print(attempt(lambda: mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)))
for n in os.listdir(d):
    os.remove(os.path.join(d, n))
os.rmdir(d)
