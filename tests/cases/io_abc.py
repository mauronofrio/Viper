# the base classes of io are abstract ones, those of real files are not
import abc, io, os, tempfile


class W:
    def write(self, s): return len(s)


io.TextIOBase.register(W)
print(isinstance(W(), io.TextIOBase), isinstance(W(), io.IOBase), isinstance(W(), io.RawIOBase), issubclass(W, io.TextIOBase))
for c in (io.IOBase, io.RawIOBase, io.BufferedIOBase, io.TextIOBase, io.StringIO, io.BytesIO, io.TextIOWrapper, io.BufferedReader, io.FileIO):
    print(c.__name__, type(c).__name__, [b.__name__ for b in (io.IOBase, io.RawIOBase, io.BufferedIOBase, io.TextIOBase) if issubclass(c, b)])


class M(type): pass
class S(io.StringIO, metaclass=M): pass
class T(io.TextIOBase):
    def __init__(self): self.d = []
    def writable(self): return True
    def write(self, s): self.d.append(s); return len(s)
class R(io.RawIOBase):
    def __init__(self, b): self.b = b
    def readable(self): return True
    def readinto(self, b):
        n = min(len(b), len(self.b)); b[:n] = self.b[:n]; self.b = self.b[n:]
        return n


s = S("ab"); print(s.read(), type(S).__name__, isinstance(s, io.TextIOBase))
t = T(); print("x", 1, file=t); print(t.d, t.closed, isinstance(t, io.IOBase), type(T) is abc.ABCMeta); t.close(); print(t.closed)
print(io.BufferedReader(R(b"line\nmore")).readline(), R(b"abc").read(), list(io.TextIOWrapper(io.BufferedReader(R(b"a\nb")))))
fd, name = tempfile.mkstemp(); os.close(fd)
with open(name, "w+", encoding="utf-8") as f: print(isinstance(f, io.TextIOBase), isinstance(f.buffer, io.BufferedIOBase), isinstance(f.buffer.raw, io.RawIOBase), isinstance(f, io.RawIOBase))
for c in (io.IOBase, io.TextIOBase, io.RawIOBase): print(c().readable(), c().closed)
os.remove(name)
