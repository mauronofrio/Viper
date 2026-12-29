# Files in cycles, layers that go away, pipes that do not wait, text that waits in the wrapper, uninitialized objects.
import gc, io, os, warnings, weakref


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:90])
    except Exception as e: print(type(e).__name__, str(e)[:100])


f = open("xxx", "w"); print(isinstance(f, io.TextIOWrapper), type(f) is io.TextIOWrapper, isinstance(f.buffer, io.BufferedWriter), type(f.buffer.raw) is io.FileIO); f.close()
class MyFile(io.FileIO):
    def close(self): print("close"); super().close()
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    for make in (lambda: io.FileIO("xxx", "wb"), lambda: MyFile("xxx", "wb")):
        f = make(); f.write(b"ab"); f.me = f; r = weakref.ref(f); del f; gc.collect(); print(r() is None, os.path.getsize("xxx"))
    print([str(x.message)[:26] for x in w]); w.clear()
    raw = io.FileIO("xxx", "wb"); b = io.BufferedWriter(raw); b.write(b"abc"); del b; print(raw.closed, os.path.getsize("xxx"), len(w)); w.clear()
    b = open("xxx").buffer; print(b.closed); t(b.read); w.clear()
    f = open("xxx", "rb"); d = f.detach(); del f; print(d.closed, d.read(), len(w)); d.close()
    t(open, "xxx", "w", buffering=0); print(len(w))
for c in (io.BufferedReader, io.BufferedWriter, io.TextIOWrapper):
    o = c.__new__(c); t(getattr(o, "read" if c is not io.BufferedWriter else "flush"))
b = io.BufferedReader(io.BytesIO(b"abc")); t(b.__init__, io.BytesIO(b""), buffer_size=0); t(b.read)
b = io.BufferedReader(io.BytesIO(b"abc")); b.detach(); t(b.read)
x = io.TextIOWrapper(io.BytesIO(b"abc")); t(x.__init__, io.BytesIO(b""), newline="zz"); t(x.read); x = io.TextIOWrapper(io.BytesIO(b"abc")); x.detach(); t(x.read)
for k in ({"encoding": 42}, {"encoding": "\udcfe"}, {"encoding": "utf-8\0"}, {"encoding": "utf-8", "errors": 42}, {"encoding": "utf-8", "errors": "\udcfe"}, {"encoding": "utf-8", "errors": "replace\0"}, {"newline": 42}): t(io.TextIOWrapper, io.BytesIO(), **k)
x = io.TextIOWrapper(io.BytesIO(), "ascii", "replace", "\r")
for k in ({"encoding": 42}, {"encoding": "\udcfe"}, {"errors": 42}, {"errors": "\udcfe"}, {"newline": 42}, {"newline": "xyz"}): t(x.reconfigure, **k)
class Log(io.RawIOBase):
    def __init__(self): self.got = []; self.first = True
    def writable(self): return True
    def write(self, b):
        self.got.append(bytes(b)[:8] + b"%d" % len(b))
        if self.first and hasattr(self, "text"): self.first = False; self.text.write("middle")
        return len(b)
g = Log(); x = io.TextIOWrapper(g, "ascii"); x.write("abc"); x.write("def"); print(g.got); x.write("x" * 8192); print(g.got); x.write("tail"); x.flush(); print(g.got)
g = Log(); x = g.text = io.TextIOWrapper(g, "ascii"); x.write("abc"); x.write("g" * 8192); x.flush(); print(g.got)
g = Log(); x = io.TextIOWrapper(g, "ascii", line_buffering=True); x.write("a"); x.write("b\nc"); print(g.got); x.write("q\r"); print(g.got)
g = Log(); x = io.TextIOWrapper(g, "ascii", write_through=True); x.write("a"); print(g.got)
class R(io.BytesIO):
    def writable(self): return False
x = io.TextIOWrapper(R(b"abc"), "ascii"); t(x.write, "3"); print(x.read(1), x.read()); x.close()
m = io.BytesIO(); v = m.getbuffer(); u = m.getbuffer(); t(m.write, b"x"); v.release(); t(m.write, b"x"); u.release(); t(m.write, b"x")
m.close(); t(m.__setstate__, (b"", 0, None)); s = io.StringIO(); s.close(); t(s.__setstate__, ("", "", 0, None))
r, w = os.pipe(); os.set_blocking(r, False); os.set_blocking(w, False)
with open(r, "rb") as rf, open(w, "wb", buffering=1024) as wf:
    print(rf.read(), rf.raw.read(5)); n = 0
    try:
        while True: n += wf.write(b"x" * 7000)
    except BlockingIOError as e: print(type(e).__name__, e.args[1], 0 <= e.characters_written <= 7000); n += e.characters_written
    got = rf.read()
    while True:
        try: wf.flush(); break
        except BlockingIOError as e: got += rf.read() or b""
    got += rf.read() or b""; print(len(got) == n, rf.read())
f = io.FileIO("xxx", "rb"); del f.name; print(repr(f)[:15], repr(f)[-28:]); t(lambda: f.name); f.close(); print(repr(f))
t(io.FileIO, 9999); t(open, "xxx", opener=lambda n, fl: 9999); t(open, "xxx", opener=lambda n, fl: -1)
with warnings.catch_warnings(record=True) as w: warnings.simplefilter("always"); f = io.FileIO(True, "wb", closefd=False); print(w[0].message, w[0].category.__name__); f.close()
os.remove("xxx")
