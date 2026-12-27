import _hash

_SIZES = {"md5": (16, 64), "sha1": (20, 64), "sha224": (28, 64), "sha256": (32, 64), "sha384": (48, 128), "sha512": (64, 128)}
algorithms_guaranteed = algorithms_available = set(_SIZES)


class _Hash:
    def __init__(self, name, data=b""):
        self.name = name
        self.digest_size, self.block_size = _SIZES[name]
        self._parts = [bytes(data)]

    def update(self, data):
        if isinstance(data, str):
            raise TypeError("Strings must be encoded before hashing")
        self._parts.append(bytes(data))

    def digest(self):
        if len(self._parts) > 1:
            self._parts = [b"".join(self._parts)]
        return _hash.run(self.name, self._parts[0])

    def hexdigest(self): return self.digest().hex()

    def copy(self):
        h = _Hash(self.name)
        h._parts = self._parts[:]
        return h


def new(name, data=b"", *, usedforsecurity=True):
    n = name.lower().replace("-", "")
    if n not in _SIZES:
        raise ValueError("unsupported hash type " + name)
    if isinstance(data, str):
        raise TypeError("Strings must be encoded before hashing")
    return _Hash(n, data)


def md5(data=b"", *, usedforsecurity=True): return new("md5", data)
def sha1(data=b"", *, usedforsecurity=True): return new("sha1", data)
def sha224(data=b"", *, usedforsecurity=True): return new("sha224", data)
def sha256(data=b"", *, usedforsecurity=True): return new("sha256", data)
def sha384(data=b"", *, usedforsecurity=True): return new("sha384", data)
def sha512(data=b"", *, usedforsecurity=True): return new("sha512", data)


def pbkdf2_hmac(name, password, salt, iterations, dklen=None):
    import hmac
    out, i = b"", 1
    dklen = dklen or new(name).digest_size
    while len(out) < dklen:
        u = hmac.digest(password, salt + i.to_bytes(4, "big"), name)
        t = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            u = hmac.digest(password, u, name)
            t ^= int.from_bytes(u, "big")
        out += t.to_bytes(len(u), "big")
        i += 1
    return out[:dklen]


def file_digest(f, digest, /):
    h = new(digest) if isinstance(digest, str) else digest()
    h.update(f.read())
    return h
