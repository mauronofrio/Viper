import io, csv


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {e}"


for nl in ("\n", None, "", "\r", "\r\n"):
    f = io.StringIO("a\r\nb\nc\rd", newline=nl)
    print(repr(nl), repr(f.getvalue()), f.readlines(), f.newlines)
    f = io.StringIO(newline=nl)
    print(f.write("x\ny\r\nz\r"), f.write("\nw"), repr(f.getvalue()), f.tell(), f.seek(0), list(f))
f = io.StringIO("héllo wörld\nsecond\n")
print(f.read(3), f.readline(), f.readline(3), f.tell(), f.read(), repr(f.read()), repr(f.readline()))
print(f.seek(2), f.write("LLO"), f.getvalue(), f.truncate(), f.getvalue(), f.truncate(2), f.tell(), f.write("!"), repr(f.getvalue()))
print(attempt(lambda: f.write(b"x")), attempt(lambda: f.seek(-1)), attempt(lambda: f.seek(1, 1)), attempt(lambda: io.StringIO(b"x")), attempt(lambda: io.StringIO("", "q")))
print(f.seek(0, 2), f.seek(0, 1), f.encoding, f.line_buffering, f.errors, f.isatty(), f.closed)
f.close(); print(f.closed, attempt(f.getvalue), attempt(lambda: f.write("a")), attempt(f.read), attempt(lambda: next(f)))
b = io.BytesIO(b"one\ntwo\nthree")
print(b.readline(), b.read(2), b.readlines(), b.seek(-3, 2), b.read(), b.seek(1), b.write(b"XYZ"), b.getvalue(), attempt(lambda: b.write("s")), attempt(lambda: b.seek(-1)))
with b.getbuffer() as v:
    v[0:2] = b"??"
    print(len(v), b.getvalue(), attempt(lambda: b.write(b"0" * 100)))
b.seek(20); b.write(b"end"); print(b.getvalue())
a = bytearray(4); b.seek(0); print(b.readinto(a), a, b.write(memoryview(b"mem")), b.write(bytearray(b"arr")), b.getvalue(), next(b))
o = io.StringIO(); w = csv.writer(o); w.writerow(["a", 'b"c', "d,e"]); w.writerow([1, None, 2.5]); print(repr(o.getvalue()))
big = io.StringIO()
for i in range(5000):
    big.write(f"rigà {i}\n")
big.seek(0)
print(sum(len(line) for line in big), big.tell(), len(big.getvalue()))


class Sub(io.StringIO):
    def write(self, s): return super().write(s.upper())


s = Sub(); print("x", 1, file=s, end=";"); print(s.getvalue(), isinstance(s, io.TextIOBase), io.StringIO("a\nb").readlines(1))
