import sys

import _mmap

ACCESS_DEFAULT, ACCESS_READ, ACCESS_WRITE, ACCESS_COPY = 0, 1, 2, 3
PAGESIZE, ALLOCATIONGRANULARITY = _mmap.PAGESIZE, _mmap.ALLOCATIONGRANULARITY
error = OSError
if sys.platform != "win32":
    MAP_SHARED, MAP_PRIVATE, PROT_READ, PROT_WRITE, PROT_EXEC = 1, 2, 1, 2, 4
    MAP_ANON = MAP_ANONYMOUS = 0x20 if sys.platform == "linux" else 0x1000


class mmap:
    def __init__(self, fileno, length, *args, **kwargs):
        names = ("tagname", "access", "offset") if sys.platform == "win32" else ("flags", "prot", "access", "offset")
        o = dict(zip(names, args))
        o.update(kwargs)
        access, offset, flags, prot = o.get("access", 0), o.get("offset", 0), o.get("flags", 0), o.get("prot", 0)
        self._h = None
        if length < 0:
            raise OverflowError("memory mapped length must be positive")
        if offset < 0:
            raise OverflowError("memory mapped offset must be positive")
        if access not in (0, 1, 2, 3):
            raise ValueError("mmap invalid access parameter.")
        if fileno != -1:
            size = _mmap.file_size(fileno)
            if length == 0:
                if size == 0:
                    raise ValueError("cannot mmap an empty file")
                if offset >= size:
                    raise ValueError("mmap offset is greater than file size")
                length = size - offset
        self._fd, self._access, self._n, self._pos = fileno, access, length, 0
        if sys.platform != "win32" and access == 0 and prot and not prot & 2:
            self._access = ACCESS_READ
        tag = o.get("tagname")
        if tag is not None and not isinstance(tag, str):
            raise TypeError(f"expected str or None for 'tagname', not {type(tag).__name__}")
        if tag is not None and "\0" in tag:
            raise ValueError("embedded null character")
        self._offset = offset
        self._h = _mmap.map(fileno, length, access or ACCESS_WRITE, offset, flags, prot, tag or None)

    @property
    def closed(self): return self._h is None

    def _live(self):
        if self._h is None:
            raise ValueError("mmap closed or invalid")
        return self._h

    def _writable(self):
        self._live()
        if self._access == ACCESS_READ:
            raise TypeError("mmap can't modify a readonly memory map.")

    def close(self):
        if self._h is not None:
            if _mmap.views(self._h):
                raise BufferError("cannot close exported pointers exist")
            h, self._h = self._h, None
            _mmap.close(h)

    def __enter__(self):
        self._live()
        return self

    def __exit__(self, *exc): self.close()

    def __len__(self):
        self._live()
        return self._n

    def __buffer__(self, flags): return _mmap.view(self._live(), self._access == ACCESS_READ, self)
    def __bytes__(self): return _mmap.read(self._live(), 0, self._n)

    def _index(self, i):
        i = i.__index__()
        if i < 0:
            i += self._n
        if not 0 <= i < self._n:
            raise IndexError("mmap index out of range")
        return i

    def __getitem__(self, i):
        h = self._live()
        if not isinstance(i, slice):
            return _mmap.byte(h, self._index(i))
        a, b, step = i.indices(self._n)
        if step == 1:
            return _mmap.read(h, a, max(0, b - a))
        return bytes([_mmap.byte(h, k) for k in range(a, b, step)])

    def __setitem__(self, i, value):
        self._writable()
        if not isinstance(i, slice):
            i = self._index(i)
            if not isinstance(value, int):
                raise TypeError("mmap item value must be an int")
            if not 0 <= value < 256:
                raise ValueError("mmap item value must be in range(0, 256)")
            _mmap.write(self._h, i, bytes([value]))
            return
        value = bytes(memoryview(value))
        where = range(*i.indices(self._n))
        if len(value) != len(where):
            raise IndexError("mmap slice assignment is wrong size")
        if where.step == 1:
            _mmap.write(self._h, where.start, value)
        else:
            for k, x in zip(where, value):
                _mmap.write(self._h, k, bytes([x]))

    def __iter__(self):
        for i in range(self._n):
            yield self[i:i + 1]

    def __contains__(self, x):
        if isinstance(x, int):
            x = bytes([x])
        return self.find(x, 0) >= 0

    def _search(self, sub, start, end, right):
        a, b, _ = slice(self._pos if start is None else start, end).indices(len(self))
        return _mmap.find(self._h, sub, a, b, right)

    def find(self, sub, start=None, end=None): return self._search(sub, start, end, False)
    def rfind(self, sub, start=None, end=None): return self._search(sub, start, end, True)

    def read(self, n=None):
        h = self._live()
        left = max(0, self._n - self._pos)
        n = left if n is None or n < 0 else min(n, left)
        r = _mmap.read(h, self._pos, n) if n else b""
        self._pos += n
        return r

    def read_byte(self):
        self._live()
        if self._pos >= self._n:
            raise ValueError("read byte out of range")
        self._pos += 1
        return _mmap.byte(self._h, self._pos - 1)

    def readline(self):
        i = _mmap.find(self._live(), b"\n", min(self._pos, self._n), self._n, False)
        return self.read(None if i < 0 else i + 1 - self._pos)

    def write(self, data):
        self._writable()
        n = _mmap.write(self._h, self._pos, data)
        self._pos += n
        return n

    def write_byte(self, x):
        self._writable()
        if self._pos >= self._n:
            raise ValueError("write byte out of range")
        _mmap.write(self._h, self._pos, bytes([x]))
        self._pos += 1

    def seek(self, pos, whence=0):
        self._live()
        if whence not in (0, 1, 2):
            raise ValueError("unknown seek type")
        pos += (0, self._pos, self._n)[whence]
        if not 0 <= pos <= self._n:
            raise ValueError("seek out of range")
        self._pos = pos
        return pos

    def tell(self):
        self._live()
        return self._pos

    def seekable(self): return True

    def size(self):
        self._live()
        return self._n if self._fd == -1 else _mmap.file_size(self._fd)

    def move(self, dest, src, count):
        self._writable()
        if dest < 0 or src < 0 or count < 0:
            raise ValueError("source, destination, or count out of range")
        _mmap.move(self._h, dest, src, count)

    def flush(self, offset=0, size=None):
        _mmap.flush(self._live(), offset, self._n - offset if size is None else size)

    def resize(self, newsize):
        self._live()
        if _mmap.views(self._h):
            raise BufferError("mmap can't resize with extant buffers exported.")
        if self._access in (ACCESS_READ, ACCESS_COPY):
            raise TypeError("mmap can't resize a readonly or copy-on-write memory map.")
        if newsize < 0:
            raise ValueError("new size out of range")
        _mmap.resize(self._h, self._fd, newsize, self._offset)
        self._n = newsize

    def __repr__(self):
        if self._h is None:
            return "<mmap.mmap closed=True>"
        return f"<mmap.mmap closed=False, access=ACCESS_{('DEFAULT', 'READ', 'WRITE', 'COPY')[self._access]}, length={self._n}, pos={self._pos}, offset={self._offset}>"
