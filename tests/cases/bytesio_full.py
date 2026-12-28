# BytesIO against a plain model, its views, its errors.
import copy, io, pickle, random, time
def show(f, *a, **k):
    try: print(f(*a, **k))
    except Exception as e: print(type(e).__name__, e)
r = random.Random(9)
for start in (b"", b"hello\nworld\n\nend"):
    f, m, p = io.BytesIO(start), bytearray(start), 0; log = []
    for step in range(4000):
        k = r.randrange(12); n = r.randrange(-1, 30)
        if k < 3:
            d = bytes(r.choices(b"ab\n", k=max(n, 0))); assert f.write(d if k else bytearray(d) if step % 2 else memoryview(d)) == len(d)
            if d:
                if p > len(m): m.extend(bytes(p - len(m)))
                m[p:p + len(d)] = d; p += len(d)
        elif k < 5: e = len(m) if n < 0 else min(len(m), p + n); x = bytes(m[p:e]); assert (f.read(n) if k == 3 else f.read1(n)) == x; p += len(x)
        elif k < 7:
            i = m.find(b"\n", p); e = i + 1 if i >= 0 else len(m); e = min(e, p + n) if n >= 0 and k == 5 else e; x = bytes(m[p:e]); assert (f.readline(n) if k == 5 else next(f, b"")) == x; p += len(x)
        elif k == 7: w = r.randrange(3); q = r.randrange(40) - (15 if w else 0); p = max(0, q + (0, p, len(m))[w]); assert f.seek(q, w) == p
        elif k == 8: assert f.tell() == p
        elif k == 9 and not step % 7: q = r.randrange(60); assert f.truncate(q) == q; del m[q:]
        elif k == 10: b = bytearray(5); c = f.readinto(b); x = m[p:p + 5]; assert c == len(x) and b[:c] == x; p += c
        else: assert f.getvalue() == bytes(m) and len(f.getbuffer()) == len(m)
    print(len(m), p, f.tell())
f = io.BytesIO(b"abcdef"); v = f.getbuffer(); v[1] = 90; print(f.getvalue(), f.read(3)); show(f.write, b"x"); show(f.truncate, 2); show(f.close); print(f.closed, len(v)); v.release(); f.write(b"x"); print(f.getvalue())
def tmp(): return bytes(f.getbuffer()[:2])
print(tmp(), f.write(b"!!!!"), f.getvalue()); f.seek(20); f.write(b"z"); print(f.getvalue()); f.seek(50); print(f.read(), f.readline(), f.write(b""), len(f.getvalue()))
f = io.BytesIO(b"a\nb\nc"); print(f.readlines(), f.readlines(), f.seek(0), list(f), f.seek(0), f.readlines(2), f.seek(1), f.readline(0)); f.writelines([b"1", b"2"]); print(f.getvalue(), f.readable(), f.writable(), f.seekable(), f.isatty())
for a in (lambda: f.write("s"), lambda: f.write(5), lambda: f.seek(-1), lambda: f.seek(0, 5), lambda: f.seek("a"), lambda: f.read("a"), lambda: f.truncate(-1), lambda: f.fileno(), lambda: io.BytesIO("a"), lambda: io.BytesIO(5), lambda: f.seek(1.5), lambda: f.read(None), lambda: f.readinto(b"ro"), lambda: f.detach()): show(a)
f.seek(2); f.tag = 5; g = pickle.loads(pickle.dumps(f)); print(g.getvalue(), g.tell(), g.tag); g = copy.copy(f); g.write(b"Q"); print(f.getvalue(), g.getvalue())
with io.BytesIO(b"abc") as f: print(f.read(1), f.closed)
print(f.closed); f.close()
for a in (f.read, f.getvalue, f.tell, f.getbuffer, lambda: f.write(b""), lambda: f.seek(0), lambda: next(f), f.readline, f.flush, lambda: iter(f) is f, f.readable, lambda: f.__enter__()): show(a)
class B(io.BytesIO):
    n = 0
    def write(s, b): s.n += 1; return super().write(b)
    def read(s, n=-1): return super().read(n).upper()
    def close(s): print("closing", s.getvalue()); super().close()
b = B(b"xy"); b.write(b"a"); b.writelines([b"q", b"w"]); b.seek(0); print(b.n, b.read(), isinstance(b, io.BufferedIOBase), isinstance(b, io.IOBase)); b.close()
t = io.TextIOWrapper(io.BytesIO("é\nb".encode()), "utf-8"); print(t.read(), t.buffer.getvalue()); print(io.BufferedReader(io.BytesIO(b"buffered")).read(3)); b = io.BytesIO.__new__(io.BytesIO); b.__init__(b"re"); b.read(1); b.__init__(b"new"); print(b.read(), io.BytesIO(initial_bytes=b"kw").read(), io.BytesIO(None).read())
t = time.perf_counter(); f = io.BytesIO(bytes(2000000))
for i in range(20000): f.seek(i * 90); f.write(b"12345678")
print("fast", time.perf_counter() - t < 2)
