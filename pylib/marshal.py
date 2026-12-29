"""CPython's marshal format for values. There are no code objects in a compiled program."""
import struct as _struct
import sys as _sys

version = 4
_REF = 0x80
_DEEP = 2000 if _sys.platform != "win32" else 1000
_ATOMS = {None: b"N", True: b"T", False: b"F", StopIteration: b"S", Ellipsis: b"."}


class _Writer:
    def __init__(self, version):
        self.version, self.out, self.refs, self.count, self.depth = version, bytearray(), {}, {}, 0

    def survey(self, x):
        """How many times each object appears: only those that come back need a reference."""
        todo, n = [x], self.count
        while todo:
            x = todo.pop()
            t = type(x)
            if t in (tuple, list, set, frozenset, dict, str, bytes, int, float, complex):
                k = n.get(id(x), 0)
                n[id(x)] = k + 1
                if k:
                    continue
                if t is dict:
                    for a, b in x.items():
                        todo.append(a)
                        todo.append(b)
                elif t in (tuple, list, set, frozenset):
                    todo.extend(x)

    def size(self, n):
        if n > 0x7fffffff:
            raise ValueError("unmarshallable object")
        self.out += n.to_bytes(4, "little")

    def text(self, x):
        self.size(len(x))
        self.out += x

    def dump(self, x):
        self.depth += 1
        if self.depth > _DEEP:
            raise ValueError("object too deeply nested to marshal")
        if x is None or x is True or x is False or x is StopIteration or x is Ellipsis:
            self.out += _ATOMS[x]
        else:
            flag = 0
            if self.version >= 3 and self.count.get(id(x), 0) > 1:
                k = self.refs.get(id(x))
                if k is not None:
                    self.out += b"r"
                    self.size(k)
                    self.depth -= 1
                    return
                self.refs[id(x)] = len(self.refs)
                flag = _REF
            self.value(x, type(x), flag)
        self.depth -= 1

    def value(self, x, t, flag):
        out = self.out
        if t is int:
            if -0x80000000 <= x <= 0x7fffffff:
                out.append(105 | flag)
                out += x.to_bytes(4, "little", signed=True)
            else:
                out.append(108 | flag)
                n, digits = abs(x), []
                while n:
                    digits.append((n & 0x7fff).to_bytes(2, "little"))
                    n >>= 15
                out += (len(digits) if x > 0 else -len(digits)).to_bytes(4, "little", signed=True)
                out += b"".join(digits)
        elif t is float:
            if self.version > 1:
                out.append(103 | flag)
                out += _struct.pack("<d", x)
            else:
                out.append(102 | flag)
                self.number(x)
        elif t is complex:
            if self.version > 1:
                out.append(121 | flag)
                out += _struct.pack("<dd", x.real, x.imag)
            else:
                out.append(120 | flag)
                self.number(x.real)
                self.number(x.imag)
        elif t is bytes:
            out.append(115 | flag)
            self.text(x)
        elif t is str:
            if self.version >= 4 and x.isascii():
                if len(x) < 256:
                    out.append(122 | flag)
                    out.append(len(x))
                    out += x.encode()
                else:
                    out.append(97 | flag)
                    self.text(x.encode())
            else:
                out.append(117 | flag)
                self.text(x.encode("utf8", "surrogatepass"))
        elif t is tuple:
            if self.version >= 4 and len(x) < 256:
                out.append(41 | flag)
                out.append(len(x))
            else:
                out.append(40 | flag)
                self.size(len(x))
            for v in x:
                self.dump(v)
        elif t is list:
            out.append(91 | flag)
            self.size(len(x))
            for v in x:
                self.dump(v)
        elif t is dict:
            out.append(123 | flag)
            for k, v in x.items():
                self.dump(k)
                self.dump(v)
            out += b"0"
        elif t is set or t is frozenset:
            out.append((60 if t is set else 62) | flag)
            self.size(len(x))
            for v in sorted(x, key=_alone) if len(x) > 1 else x:          # the same bytes whatever the order in the set
                self.dump(v)
        else:
            try:
                data = memoryview(x).tobytes()
            except TypeError:
                raise ValueError("unmarshallable object") from None
            out.append(115 | flag)
            self.text(data)

    def number(self, x):
        s = f"{x:.17g}".encode()
        self.out.append(len(s))
        self.out += s


def _alone(x): return dumps(x, version)


class _Reader:
    def __init__(self, read): self.read, self.refs, self.depth = read, [], 0

    def take(self, n):
        r = self.read(n)
        if len(r) < n:
            raise EOFError("marshal data too short")
        return r

    def int(self): return int.from_bytes(self.take(4), "little", signed=True)

    def size(self, what):
        n = self.int()
        if n < 0:
            raise ValueError(f"bad marshal data ({what} size out of range)")
        return n

    def number(self): return float(self.take(self.take(1)[0]))

    def keep(self, flag, x):
        if flag:
            self.refs.append(x)
        return x

    def item(self, what):
        r = self.load()
        if r is _NULL:
            raise TypeError(f"NULL object in marshal data for {what}")
        return r

    def load(self):
        c = self.read(1)
        if not c:
            raise EOFError("EOF read where object expected")
        self.depth += 1
        if self.depth > _DEEP:
            raise ValueError("recursion limit exceeded")
        flag = c[0] & _REF
        r = self.value(chr(c[0] & 0x7f), flag)
        self.depth -= 1
        return r

    def value(self, c, flag):
        if c == "0":
            return _NULL
        if c == "N":
            return None
        if c == "T":
            return True
        if c == "F":
            return False
        if c == "S":
            return StopIteration
        if c == ".":
            return Ellipsis
        if c == "i":
            return self.keep(flag, self.int())
        if c == "l":
            n = self.int()
            r = 0
            data = self.take(2 * abs(n))
            for i in range(0, len(data), 2):
                d = data[i] | data[i + 1] << 8
                if d > 0x7fff:
                    raise ValueError("bad marshal data (digit out of range in long)")
                r |= d << 15 * (i // 2)
            if n and not d:
                raise ValueError("bad marshal data (unnormalized long data)")
            return self.keep(flag, -r if n < 0 else r)
        if c == "g":
            return self.keep(flag, _struct.unpack("<d", self.take(8))[0])
        if c == "f":
            return self.keep(flag, self.number())
        if c == "y":
            return self.keep(flag, complex(*_struct.unpack("<dd", self.take(16))))
        if c == "x":
            a = self.number()
            return self.keep(flag, complex(a, self.number()))
        if c == "s":
            return self.keep(flag, bytes(self.take(self.size("bytes object"))))
        if c in "zZ":
            return self.keep(flag, self.take(self.take(1)[0]).decode("latin-1"))
        if c in "aA":
            return self.keep(flag, self.take(self.size("string")).decode("latin-1"))
        if c in "ut":
            return self.keep(flag, self.take(self.size("string")).decode("utf8", "surrogatepass"))
        if c in ")(>":
            what = "set" if c == ">" else "tuple"
            n = self.take(1)[0] if c == ")" else self.size(what)
            at = len(self.refs)
            if flag:
                self.refs.append(_NULL)
            r = [self.item(what) for _ in range(n)]
            r = tuple(r) if what == "tuple" else frozenset(r)
            if flag:
                self.refs[at] = r
            return r
        if c == "[":
            n = self.size("list")
            r = self.keep(flag, [])
            for _ in range(n):
                r.append(self.item("list"))
            return r
        if c == "<":
            n = self.size("set")
            r = self.keep(flag, set())
            for _ in range(n):
                r.add(self.item("set"))
            return r
        if c == "{":
            r = self.keep(flag, {})
            while (k := self.load()) is not _NULL:
                v = self.load()
                if v is _NULL:
                    break
                r[k] = v
            return r
        if c == "r":
            n = self.int()
            if not 0 <= n < len(self.refs) or self.refs[n] is _NULL:
                raise ValueError("bad marshal data (invalid reference)")
            return self.refs[n]
        if c == "c":
            raise ValueError("bad marshal data (code objects are not supported by Viper)")
        raise ValueError("bad marshal data (unknown type code)")


_NULL = object()


def _deeply(f, *args):
    """f(*args) with room for the calls of the deepest value allowed, which in C do not count."""
    limit = _sys.getrecursionlimit()
    _sys.setrecursionlimit(limit + 3 * _DEEP)
    try:
        return f(*args)
    finally:
        _sys.setrecursionlimit(limit)


def dumps(value, version=version, /, *, allow_code=True):
    w = _Writer(version)
    if version >= 3:
        w.survey(value)
    _deeply(w.dump, value)
    return bytes(w.out)


def dump(value, file, version=version, /, *, allow_code=True): return file.write(dumps(value, version))


def loads(bytes, /, *, allow_code=True):
    try:
        data, at = memoryview(bytes).cast("B"), 0
    except TypeError:
        raise TypeError(f"a bytes-like object is required, not '{type(bytes).__name__}'") from None

    def read(n):
        nonlocal at
        r = data[at:at + n].tobytes()
        at += n
        return r
    return _whole(_Reader(read))


def load(file, /, *, allow_code=True):
    data = file.read(0)
    if not isinstance(data, _BYTES):
        raise TypeError(f"file.read() returned not bytes but {type(data).__name__}")
    return _whole(_Reader(file.read))


_BYTES = bytes


def _whole(r):
    x = _deeply(r.load)
    if x is _NULL:
        raise TypeError("NULL object in marshal data for object")
    return x
