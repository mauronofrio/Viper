import io, os, sys, array, tempfile, warnings, pickle, codecs
def show(label, f):
    try: r = f()
    except Exception as e: print(label, type(e).__name__, str(e).replace(d, "D"))
    else: print(label, repr(r).partition(" object at ")[0].replace(d, "D"))
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a.txt"); b = os.fsencode(p)
    fd = os.open(b, os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0)); print(os.write(fd, b"one\ntwo\n")); os.close(fd)
    print(sorted(os.listdir(d)), open(b).read(), os.stat(b).st_size, os.path.getsize(b)); 
    class F(io.FileIO):
        def close(self): print("closing"); super().close()
    f = F(p, "r"); print(f.read(3), f.closed); f.close(); print(f.closed, repr(f)[:30].count("F")); f.close()
    f = F(p); del f
    f = open(p, "wb", buffering=0)
    def bad(): raise OSError("flush")
    f.flush = bad; show("close", f.close); print(f.closed)
    f = open(p, "w")
    def bad(): raise OSError("flush text")
    f.flush = bad; show("close", f.close); print(f.closed)
    for mode, kw in (("wb", {}), ("wb", {"buffering": 0}), ("w", {}), ("rb", {}), ("r", {}), ("w+", {}), ("w+b", {})):
        f = open(p, mode, **kw); f.close()
        for name, a in (("flush", ()), ("fileno", ()), ("isatty", ()), ("__iter__", ()), ("peek", (1,)), ("read", ()), ("read1", (5,)), ("readall", ()), ("readinto", (bytearray(9),)), ("readinto1", (bytearray(9),)), ("readline", ()), ("readlines", ()), ("readlines", (1,)), ("seek", (0,)), ("tell", ()), ("truncate", ()), ("write", (b"" if "b" in mode else "",)), ("writelines", ([],)), ("__next__", ()), ("readable", ()), ("writable", ()), ("seekable", ()), ("__enter__", ())):
            if hasattr(f, name): show(f"{mode} {kw} {name}", lambda: getattr(f, name)(*a))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        f = open(p, "rb"); f = None; f = open(p, "w", encoding="ascii"); f = None; f = open(p, "wb", buffering=0); f = None; f = open(p, "rb"); f.close(); f = None
        print([(x.category.__name__, str(x.message).replace(repr(p)[1:-1], "P")) for x in w])
    with open(p, "wb") as f: f.write(b"abc")
    fd = os.open(p, os.O_RDONLY); f = io.FileIO(fd); os.close(fd)
    for g in (lambda: f.seek(0), f.tell, lambda: f.read(1), f.close): show("bad fd", g)
    f = io.FileIO(p); f.name = "x"; print(f.name, repr(f)); f.close(); show("readonly", lambda: setattr(f, "mode", 1)); show("closefd", lambda: setattr(f, "closefd", 1)); show("mode", lambda: io.FileIO(p, 5)); print(io.FileIO(p)._blksize > 0)
x = bytearray(b"a"); x += array.array("b", [98, 99]); print(x, x + array.array("b", [1]), b"q" + memoryview(b"r"))
for t, v in ((io.StringIO, "a"), (io.BytesIO, b"a")):
    s = t(v); s.close()
    for name, a in (("isatty", ()), ("writelines", ([],)), ("flush", ()), ("__iter__", ()), ("__enter__", ()), ("getvalue", ()), ("readable", ()), ("tell", ()), ("truncate", ()), ("line_buffering", None), ("newlines", None), ("readlines", ()), ("close", ()), ("fileno", ()), ("detach", ()), ("readinto", (bytearray(2),))):
        show(f"{t.__name__} {name}", lambda: getattr(s, name) if a is None else getattr(s, name)(*a))
s = io.BytesIO(); m = s.getbuffer(); show("write", lambda: s.write(b"a")); show("write", lambda: s.write(b"")); show("trunc", lambda: s.truncate(0)); show("close", s.close); m.release(); show("write", lambda: s.write(b"a"))
s = io.BytesIO(b"1234567890"); a = array.array("b", map(ord, "hello world")); print(s.readinto(a), a.tobytes()); print(s.seek(0), s.readinto(a), s.readinto(a), s.readinto(bytearray(0)))
for t, st in ((io.BytesIO, [(b"no", 0), (b"x", "a", None), (b"x", -1, None), (b"x", 0, 5), ("x", 0, None), 5, (b"12345", 3, {"k": 1})]), (io.StringIO, [("no", "\n", 0), ("x", "\n", "a", None), ("x", 5, 0, None), ("x", "\n", -1, None), ("x", "\n", 0, 5), (b"x", "\n", 0, None), ("a\nb", "\n", 1, {"k": 2})])):
    for z in st:
        s = t(); show(f"{t.__name__} setstate {z}", lambda: s.__setstate__(z))
    print(s.getvalue(), s.tell(), s.k)
e = codecs.getincrementalencoder("utf-8")(); print(type(e).__name__, pickle.loads(pickle.dumps(e)).encode("é"))
import copy
d8 = codecs.getincrementaldecoder("utf-8")(); print(repr(d8.decode(b"a\xc3"))); d9 = copy.copy(d8); print(d9.decode(b"\xa9"), pickle.loads(pickle.dumps(d8)).decode(b"\xa8"))
d8 = codecs.getincrementaldecoder("utf-16")("ignore"); d8.decode(b"\xff\xfea"); print(pickle.loads(pickle.dumps(d8)).decode(b"\0"), pickle.loads(pickle.dumps(codecs.getincrementalencoder("latin-1")("replace"))).encode("\u20ac"))
