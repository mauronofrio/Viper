# StringIO against a plain model, in every newline mode.
import copy, io, pickle, random, time
def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except Exception as e: print(type(e).__name__, e)
r = random.Random(11)
for start, letters in (("", "ab\n"), ("hé\nwo😀\n\nend", "aé😀\n"), ("plain\ntext", "xé\n")):
    f, m, p = io.StringIO(start), list(start), 0
    for step in range(4000):
        k = r.randrange(11); n = r.randrange(-1, 20)
        if k < 3:
            d = "".join(r.choices(letters, k=max(n, 0))); assert f.write(d) == len(d)
            if d:
                if p > len(m): m.extend("\0" * (p - len(m)))
                m[p:p + len(d)] = d; p += len(d)
        elif k < 5: e = len(m) if n < 0 else min(len(m), p + n); x = "".join(m[p:e]); assert f.read(n) == x; p += len(x)
        elif k < 7:
            e = next((i + 1 for i in range(p, len(m)) if m[i] == "\n"), len(m)); e = min(e, p + n) if n >= 0 and k == 5 else e; x = "".join(m[p:e]); assert (f.readline(n) if k == 5 else next(f, "")) == x; p += len(x)
        elif k == 7: p = r.randrange(40); assert f.seek(p) == p
        elif k == 8: assert f.tell() == p and f.seek(0, 1) == p
        elif k == 9:
            if step % 7 == 0: q = r.randrange(60); assert f.truncate(q) == q; del m[q:]
            elif step % 7 == 1: p = f.seek(0, 2); assert p == len(m)
        else: assert f.getvalue() == "".join(m)
    print(len(m), p, f.tell())
text = "a\nb\r\nc\rd\r\r\n\n"
for nl in (None, "", "\n", "\r", "\r\n"):
    f = io.StringIO(text, nl); print(repr(nl), repr(f.getvalue()), f.readlines(), f.newlines, f.seek(0), repr(f.readline(1)), repr(f.read(3)), repr(f.readline())); f.write("x\ny\r\nz"); f.seek(0); print(list(f), f.newlines, f.tell())
for a in (lambda: io.StringIO(5), lambda: io.StringIO("", 5), lambda: io.StringIO("", "x"), lambda: f.write(b"s"), lambda: f.write(5), lambda: f.seek(-1), lambda: f.seek(1, 1), lambda: f.seek(0, 5), lambda: f.seek("a"), lambda: f.read("a"), lambda: f.read(1.5), lambda: f.truncate(-1), lambda: f.fileno(), lambda: f.detach(), lambda: f.read(None), lambda: io.StringIO(None).read(), lambda: io.StringIO(initial_value="q", newline=None).read()): show(a)
f = io.StringIO("one\ntwo"); f.read(2); f.tag = 1; g = pickle.loads(pickle.dumps(f)); print(repr(g.read()), g.tag); g = copy.copy(f); g.write("Q"); print(f.getvalue(), g.getvalue(), f.encoding, f.errors, f.line_buffering, f.closed, f.readable(), f.isatty()); f.writelines(["1", "2"]); print(f.getvalue()); print("p", 1, file=f, end="!"); print(repr(f.getvalue()))
f.close(); f.close()
for a in (f.read, f.getvalue, f.tell, lambda: f.write(""), lambda: f.seek(0), lambda: next(f), f.readline, lambda: f.closed, f.readable, lambda: f.line_buffering, lambda: f.newlines, lambda: f.truncate(0)): show(a)
class U(io.StringIO):
    n = 0
    def write(s, b): s.n += 1; return super().write(b.upper())
    def readline(s, *a): return "<" + super().readline(*a) + ">"
u = U("ab\ncd"); print(u.write("x"), u.writelines(["y", "z"]), u.n, u.getvalue(), isinstance(u, io.TextIOBase)); u.seek(0); print(u.readline(), next(u, "none")); print("text", file=u); print(u.n, u.getvalue())
t = time.perf_counter(); f = io.StringIO("é" + "x" * 1000000)
for i in range(3000): f.seek(i * 90); f.write("12345678")
for i in range(200000): f.write("ab\n")
print("fast", time.perf_counter() - t < 3)
