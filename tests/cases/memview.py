import struct, io
def t(f):
    try: print(f())
    except (TypeError, ValueError, IndexError) as e: print(type(e).__name__, e)
b = bytearray(b"hello world"); m = memoryview(b)
m[0] = 72; m[6:11] = b"WORLD"; print(b, len(m), m[1], m[-1], bytes(m[2:4]), m[2:4].tobytes(), m.nbytes, m.itemsize, m.format, m.readonly)
n = m[6:]; n[:2] = b"xy"; print(b, n == b"xyRLD", b"xyRLD" == n, n.tolist(), list(n)[:2], n.obj is b)
r = memoryview(b"abc"); print(r.readonly, hash(r) == hash(b"abc"), r.hex(), 97 in r, bytes(r[::-1]), m.cast("B")[0])
def ro(): r[0] = 1
def sz(): m[0:2] = b"abc"
t(ro); t(sz); t(lambda: r[5]); t(lambda: memoryview("s"))
print(b"".join([r, b"-", m[:3]]), b"x" + r, struct.unpack(">H", m[:2]), int.from_bytes(r, "big"), isinstance(r, memoryview), isinstance(r, bytes), bytearray(r))
o = io.BytesIO(); o.write(r); o.write(m[:2]); print(o.getvalue()); o.seek(0); q = bytearray(4); print(o.readinto(q), q, o.readinto(memoryview(q)[1:]), q)
with memoryview(b) as w: print(w[0])
t(lambda: w[0])
class Raw(io.RawIOBase):
    def __init__(self, d): self.d = d
    def readable(self): return True
    def readinto(self, b):
        n = min(3, len(b), len(self.d)); b[:n] = self.d[:n]; self.d = self.d[n:]; return n
print(Raw(b"abcdefg").read(), Raw(b"abcdefg").read(2)); f = io.BufferedReader(Raw(b"one\ntwo\nthree"), 5); print(f.readline(), f.peek(1)[:1], f.read(2), f.read1(10), f.read(), f.read(), f.closed)
f = io.TextIOWrapper(io.BufferedReader(Raw("riga è\r\ndue\n\nfine".encode())), encoding="utf-8"); print(ascii(f.readline()), ascii(list(f)))
class W(io.RawIOBase):
    out = b""
    def writable(self): return True
    def write(self, b): self.out += bytes(b[:4]); return min(4, len(b))
raw = W(); f = io.BufferedWriter(raw, 8); f.write(b"0123"); print(raw.out); f.write(b"456789"); f.flush(); print(raw.out); f = io.TextIOWrapper(io.BytesIO(), encoding="latin-1", newline="\n"); f.write("è\n"); f.flush(); print(f.buffer.getvalue())
