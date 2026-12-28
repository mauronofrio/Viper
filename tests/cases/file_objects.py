import io
import os
import tempfile

d = tempfile.mkdtemp()
n = os.path.join(d, "a.txt")


class P:
    def __init__(self, p): self.p = p
    def __fspath__(self): return self.p
    def __str__(self): return "wrong"


with open(P(n), "w") as f:
    f.write("héllo\nx\r\ny")
    print(f.name == n, type(f).__name__, f.mode, f.encoding.lower(), f.errors, f.newlines, f.line_buffering, f.write_through, f.closed)
    print(type(f.buffer).__name__, f.buffer.mode, type(f.buffer.raw).__name__, f.buffer.raw.mode, f.buffer.name == n, f.writable(), f.readable(), f.seekable(), f.isatty())
print(f.closed, open(n.encode()).name == n.encode(), open(P(n.encode()), encoding="utf-8").readline())
for mode in ("rb", "wb", "ab", "r+b", "xb"):
    p = n if mode == "rb" else os.path.join(d, "m" + mode)
    if mode == "r+b": open(p, "w").close()
    with open(p, mode) as f: print(mode, type(f).__name__, f.mode, f.readable(), f.writable(), f.raw.mode, f.raw.closefd)
with open(n, "rb", buffering=0) as f: print(type(f).__name__, f.mode, f.read(4), f.readall())
for bad in (P(5), object(), None, 1.5, []):
    try:
        open(bad)
    except TypeError as e:
        print(str(e)[:80])
for args in ((n, "q"), (n, "rw"), (n, "rbt"), (n, "br+x"), (n, ""), (n, "rb", -1, "utf-8"), (n, "r", 0), (n, "rb", -1, None, "strict"), (n, "r", -1, None, None, "z"), (n, 5)):
    try:
        open(*args)
    except (TypeError, ValueError) as e:
        print(type(e).__name__, e)
try:
    open("nofile.txt")
except FileNotFoundError as e:
    print(e, e.filename)
with open(n, newline="") as f: print(repr(f.read()))
with open(n) as f:
    print(repr(f.read()), f.newlines)
with open(n, "r+", encoding="utf-8") as f:
    f.seek(0, 2)
    f.write("END")
    f.seek(0)
    print(f.readline(), f.tell() > 0, f.read()[-3:])
with open(n, encoding="ascii", errors="replace") as f: print(ascii(f.readline()))
with open(n, "w", newline="\r\n") as f: f.write("a\nb\n")
print(open(n, "rb").read())
f = open(n, "w", encoding="utf-8")
f.write("zz")
f.reconfigure(line_buffering=True, newline="\n")
print(f.line_buffering, f.write("a\n"), open(n).read())
f.close()
for op in (lambda: f.write("x"), lambda: f.read(), lambda: next(f), lambda: f.seek(0), lambda: f.fileno(), lambda: f.__enter__(), lambda: f.flush()):
    try:
        op()
    except ValueError as e:
        print(e)
with open(n) as f:
    for op in (lambda: f.write("x"), lambda: f.seek(1, 1), lambda: f.seek(-1), lambda: f.read("a")):
        try:
            op()
        except (io.UnsupportedOperation, ValueError, TypeError) as e:
            print(type(e).__name__, e)
with open(n, "wb") as f:
    print(f.write(b"0123456789"), f.write(memoryview(b"ab")), f.write(bytearray(b"c")), f.tell())
    try:
        f.write("s")
    except TypeError as e:
        print(e)
with open(n, "r+b") as f:
    b = bytearray(4)
    print(f.readinto(b), b, f.peek(2)[:2], f.read1(2), f.tell(), f.seek(-3, 2), f.read(), f.truncate(5), f.seek(0), f.read())
with open(n, "rb") as raw, io.TextIOWrapper(raw, "utf-8", newline="") as t: print(t.read(), t.buffer is raw)
f = open(n, encoding="utf-8")
raw = f.detach().detach()
print(raw, "closefd" in repr(raw)) if raw.closed else print(raw.closed, raw.read())
raw.close()
print(raw)
try:
    f.read()
except ValueError as e:
    print(e)
with io.FileIO(n, "w") as f: print(f.write(b"fio"), f.name == n, f.mode)
with io.BufferedReader(io.FileIO(n)) as f: print(f.read(), f.raw.name == n)
with io.BufferedWriter(io.FileIO(n, "ab")) as f: f.write(b"++")
with io.open(n, "rt") as f: print(f.read(), repr(f)[:23])
print(isinstance(f, io.TextIOBase), isinstance(f, io.IOBase), isinstance(open(n, "rb"), io.BufferedIOBase), isinstance(open(n, "rb", 0), io.RawIOBase))
fd = os.open(n, os.O_RDONLY)
with open(fd, closefd=False) as f: print(f.read(), f.name == fd)
os.close(fd)
print(open(n, opener=lambda p, fl: os.open(p, fl)).read())
f = None
import shutil
shutil.rmtree(d)
