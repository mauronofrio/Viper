# The buffered and text layers over streams that are not files of the system.
import io


class Raw(io.RawIOBase):
    """A seekable stream in memory that notes the calls it gets."""
    def __init__(self, data=b"", step=None): self.data, self.pos, self.step, self.log = bytearray(data), 0, step, []
    def readable(self): return True
    def writable(self): return True
    def seekable(self): return True

    def readinto(self, b):
        n = min(len(b), len(self.data) - self.pos, self.step or len(b))
        b[:n] = self.data[self.pos:self.pos + n]
        self.pos += n
        self.log.append(("r", n))
        return n

    def write(self, b):
        n = min(len(b), self.step or len(b))
        self.data[self.pos:self.pos + n] = bytes(b[:n])
        self.pos += n
        self.log.append(("w", n))
        return n

    def seek(self, pos, whence=0):
        self.pos = pos + (0, self.pos, len(self.data))[whence]
        return self.pos

    def tell(self): return self.pos

    def truncate(self, size=None):
        del self.data[self.pos if size is None else size:]
        return len(self.data)


def show(label, f):
    try: r = f()
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, repr(r))


# reading and writing at once
raw = Raw(b"0123456789" * 3)
f = io.BufferedRandom(raw, 8)
print(f.read(3), f.tell(), f.write(b"ABC"), f.tell(), f.read(4), f.peek(2)[:2])
f.seek(-2, 2); f.write(b"zz++"); f.flush(); print(bytes(raw.data), f.tell())
f.seek(5); print(f.truncate(), bytes(raw.data), f.readable(), f.writable(), f.seekable(), f.raw is raw)
f.seek(0); print(f.readline(), f.detach() is raw); show("detached", lambda: f.read()); show("again", f.detach)

r = io.BufferedReader(Raw(b"one\ntwo\nthree", 4), 6)
print(r.readline(), r.peek(), r.read1(2), r.read1(), r.tell(), r.seek(1), r.read(), r.read(), r.read(1))
b = bytearray(5); r.seek(0); print(r.readinto(b), b, r.seek(0), r.readlines(), r.readinto1(b), r.seek(0), r.readinto1(memoryview(b)[:2]), b)
show("size", lambda: r.read(-2)); show("whence", lambda: r.seek(0, 7)); show("write", lambda: r.write(b"a")); show("buffer", lambda: io.BufferedReader(Raw(), 0))
w = io.BufferedWriter(Raw(step=3), 4)
print(w.write(b"ab"), w.raw.log, w.write(b"cdefg"), w.tell(), w.flush(), bytes(w.raw.data), w.raw.log); show("str", lambda: w.write("a")); show("read", lambda: w.read())
w.close(); show("closed", lambda: w.write(b"a")); print(w.closed, w.raw.closed)
p = io.BufferedRWPair(Raw(b"in\nput"), Raw()); print(p.read(1), p.readline(), p.write(b"x"), p.peek(), p.readable(), p.writable(), p.seekable(), p.flush())

# text
t = io.TextIOWrapper(io.BytesIO("però\r\nché\rùltimo\n".encode()), "utf-8")
print(t.readline(), t.newlines, t.tell()); here = t.tell(); print(repr(t.read(2)), t.tell()); mid = t.tell(); rest = t.read(); print(repr(rest), t.newlines)
t.seek(mid); print(t.read() == rest, t.seek(here), repr(t.readline()), repr(t.read())); print(t)
for nl in (None, "", "\n", "\r", "\r\n"):
    print(repr(nl), io.TextIOWrapper(io.BytesIO(b"a\nb\r\nc\rd"), "ascii", newline=nl).readlines())
    o = io.BytesIO(); x = io.TextIOWrapper(o, "ascii", newline=nl if nl is not None else "\n"); x.write("a\nb"); x.flush(); print(o.getvalue())
o = io.BytesIO(); x = io.TextIOWrapper(o, "utf-16"); x.write("a"); x.write("b"); x.flush(); print(o.getvalue()); x.seek(0); print(x.read()); x.seek(0, 2); x.write("c"); x.seek(0); print(x.read())
x = io.TextIOWrapper(io.BytesIO(b"ab\xffcd"), "utf-8", "replace"); print(x.read(3), x.errors, x.encoding, x.line_buffering, x.write_through)
x = io.TextIOWrapper(io.BytesIO(b"abc\ndef"), "ascii"); next(x); show("tell", x.tell); show("reconfigure", lambda: x.reconfigure(encoding="utf-8")); print(list(x), x.tell())
x = io.TextIOWrapper(o := io.BytesIO(), "ascii", newline="\n"); x.reconfigure(encoding="latin-1", newline="\r\n", line_buffering=True); x.write("é\n"); print(o.getvalue(), x.encoding, x.errors)
show("newline", lambda: io.TextIOWrapper(io.BytesIO(), newline="x")); show("newline", lambda: io.TextIOWrapper(io.BytesIO(), newline=b"\n")); show("codec", lambda: io.TextIOWrapper(io.BytesIO(), "nothing"))
show("bytes", lambda: x.write(b"a")); show("size", lambda: x.read("a")); show("seek", lambda: x.seek(1, 1)); show("seek", lambda: x.seek(-1)); print(x.detach() is o); show("gone", lambda: x.read())
d = io.IncrementalNewlineDecoder(None, True); print(repr(d.decode("a\r")), repr(d.decode("\nb\r")), d.getstate(), repr(d.decode("", True)), d.newlines, d.reset(), d.newlines)
