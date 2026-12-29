# What a stream does when it goes without having been closed, and what it makes of a raw stream that answers wrongly.
import io, sys
class Raw(io.RawIOBase):
    def __init__(self): self.got = bytearray()
    def writable(self): return True
    def write(self, b): self.got += b; return len(b)
r = Raw(); w = io.BufferedWriter(r); w.write(b"abc"); del w; print(bytes(r.got), r.closed)
r = Raw(); t = io.TextIOWrapper(io.BufferedWriter(r), "utf-8", newline="\n"); t.write("é\n"); del t; print(bytes(r.got), r.closed)
log = []
class M(io.TextIOBase):
    def __del__(self): log.append("del"); super().__del__()
    def close(self): log.append("close"); super().close()
    def flush(self): log.append("flush"); super().flush()
m = M(); del m; print(log)
class B(io.BytesIO):
    def close(self): log.append("B"); super().close()
b = B(); del b; print(log[-1])
class Bad(io.RawIOBase):
    def close(self): raise ValueError("no")
sys.unraisablehook = lambda u: print("unraisable", u.exc_value)
b = Bad(); del b; print("end")
class Rd(io.RawIOBase):
    def __init__(self, n): self.n = n
    def readable(self): return True
    def readinto(self, b): return self.n
for n in (-1, 99999999, None, "a", 0):
    try: print(io.BufferedReader(Rd(n)).read(5))
    except Exception as e: print(type(e).__name__, e)
x = io.BufferedReader(io.BytesIO(b"abc")); x.detach(); print(repr(x))
x = io.BufferedReader(io.BytesIO(b"abc")); x.close()
for f in (lambda: x.readinto(bytearray()), lambda: x.read(), lambda: x.read1(1), lambda: x.peek(), lambda: x.readline(), lambda: x.seek(0), lambda: x.tell(), x.flush, x.readable, x.fileno):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
try: x.__init__(io.BytesIO(), 0)
except ValueError as e: print(e)
