import _hash
import _viper

__all__ = ("md5", "sha1", "sha224", "sha256", "sha384", "sha512", "blake2b", "blake2s", "sha3_224", "sha3_256", "sha3_384", "sha3_512",
           "shake_128", "shake_256", "new", "algorithms_guaranteed", "algorithms_available", "file_digest", "pbkdf2_hmac", "scrypt")
_SIZES = {"md5": (16, 64), "sha1": (20, 64), "sha224": (28, 64), "sha256": (32, 64), "sha384": (48, 128), "sha512": (64, 128),
          "sha3_224": (28, 144), "sha3_256": (32, 136), "sha3_384": (48, 104), "sha3_512": (64, 72), "shake_128": (0, 168), "shake_256": (0, 136)}
algorithms_guaranteed = {*_SIZES, "blake2b", "blake2s"}
_SIZES |= {"ripemd160": (20, 64), "sm3": (32, 64), "sha512_224": (28, 128), "sha512_256": (32, 128), "md5-sha1": (36, 64)}      # those of OpenSSL
_NAMES = {"ripemd-160": "ripemd160", "ripemd": "ripemd160", "rmd160": "ripemd160", "sha512-224": "sha512_224", "sha512-256": "sha512_256", "sha2-512/224": "sha512_224",
          "sha2-512/256": "sha512_256", "sha2-224": "sha224", "sha2-256": "sha256", "sha2-384": "sha384", "sha2-512": "sha512"}
algorithms_available = {*algorithms_guaranteed, *_SIZES}


def _check(data):
    if isinstance(data, str):
        raise TypeError("Strings must be encoded before hashing")
    if not isinstance(data, (bytes, bytearray)):
        try:
            memoryview(data)
        except TypeError:
            raise TypeError("object supporting the buffer API required") from None
    return data


class UnsupportedDigestmodError(ValueError):
    __module__ = "_hashlib"


class HASH:
    __module__ = "_hashlib"

    def __init__(self, name, handle, digest_size, block_size):
        self.name, self._h, self.digest_size, self.block_size = name, handle, digest_size, block_size

    def update(self, data, /): _hash.update(self._h, _check(data))
    def digest(self): return _hash.digest(self._h, self.digest_size)
    def hexdigest(self): return _hash.digest(self._h, self.digest_size).hex()
    def copy(self): return type(self)(self.name, _hash.copy(self._h), self.digest_size, self.block_size)
    def __repr__(self): return f"<{self.name} {type(self).__module__}.{type(self).__name__} object @ 0x{id(self):016X}>"


class HASHXOF(HASH):
    __module__ = "_hashlib"

    def digest(self, length, /):
        if length < 0:
            raise SystemError("Negative size passed to PyBytes_FromStringAndSize")
        if length >= 1 << 63:
            raise OverflowError("Python int too large to convert to C ssize_t")
        return _hash.digest(self._h, length)

    def hexdigest(self, length, /): return self.digest(length).hex()


def new(name, data=b"", *, usedforsecurity=True, **kwargs):
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    if name in ("blake2b", "blake2s"):
        return (blake2b if name == "blake2b" else blake2s)(data, **kwargs)
    if kwargs:
        raise TypeError(f"new() got an unexpected keyword argument '{next(iter(kwargs))}'")
    n = name if name in _SIZES else name.lower().replace("-", "_") if name.lower().startswith(("sha3", "shake")) else name.lower().replace("-", "")
    if n not in _SIZES:
        n = _NAMES.get(name.lower(), name.lower())
    sizes = _SIZES.get(n)
    if sizes is None:
        raise ValueError("unsupported hash type " + name)
    return _make(n, data)


def _make(name, data):
    size, block = _SIZES[name]
    h = HASH(name, _hash.new(name), size, block) if size else HASHXOF(name, _hash.new(name), size, block)
    if type(data) is not bytes:
        _check(data)
    if data:
        _hash.update(h._h, data)
    return h


def md5(string=b"", *, usedforsecurity=True): return _make("md5", string)
def sha1(string=b"", *, usedforsecurity=True): return _make("sha1", string)
def sha224(string=b"", *, usedforsecurity=True): return _make("sha224", string)
def sha256(string=b"", *, usedforsecurity=True): return _make("sha256", string)
def sha384(string=b"", *, usedforsecurity=True): return _make("sha384", string)
def sha512(string=b"", *, usedforsecurity=True): return _make("sha512", string)
def sha3_224(string=b"", *, usedforsecurity=True): return _make("sha3_224", string)
def sha3_256(string=b"", *, usedforsecurity=True): return _make("sha3_256", string)
def sha3_384(string=b"", *, usedforsecurity=True): return _make("sha3_384", string)
def sha3_512(string=b"", *, usedforsecurity=True): return _make("sha3_512", string)
def shake_128(string=b"", *, usedforsecurity=True): return _make("shake_128", string)
def shake_256(string=b"", *, usedforsecurity=True): return _make("shake_256", string)


class _Blake2(HASH):
    def __new__(cls, data=b"", /, *, digest_size=None, key=b"", salt=b"", person=b"", fanout=1, depth=1, leaf_size=0, node_offset=0, node_depth=0, inner_size=0, last_node=False, usedforsecurity=True):
        big, name = cls.block_size == 128, cls.name
        size = cls.MAX_DIGEST_SIZE if digest_size is None else digest_size
        if not 0 < size <= cls.MAX_DIGEST_SIZE:
            raise ValueError(f"digest_size must be between 1 and {cls.MAX_DIGEST_SIZE} bytes")
        key, salt, person = _viper.buffer(key), _viper.buffer(salt), _viper.buffer(person)
        if len(salt) > cls.SALT_SIZE:
            raise ValueError(f"maximum salt length is {cls.SALT_SIZE} bytes")
        if len(person) > cls.PERSON_SIZE:
            raise ValueError(f"maximum person length is {cls.PERSON_SIZE} bytes")
        if not 0 <= fanout <= 255:
            raise ValueError("fanout must be between 0 and 255")
        if not 1 <= depth <= 255:
            raise ValueError("depth must be between 1 and 255")
        if not 0 <= leaf_size < 1 << 32:
            raise OverflowError("leaf_size is too large" if leaf_size > 0 else "value must be positive")
        if not 0 <= node_offset < 1 << (64 if big else 48):
            raise OverflowError("node_offset is too large" if node_offset > 0 else "value must be positive")
        if not 0 <= node_depth <= 255:
            raise ValueError("node_depth must be between 0 and 255")
        if not 0 <= inner_size <= cls.MAX_DIGEST_SIZE:
            raise ValueError(f"inner_size must be between 0 and is {cls.MAX_DIGEST_SIZE}")
        if len(key) > cls.MAX_KEY_SIZE:
            raise ValueError(f"maximum key length is {cls.MAX_KEY_SIZE} bytes")
        p = bytes((size, len(key), fanout, depth)) + leaf_size.to_bytes(4, "little") + node_offset.to_bytes(8 if big else 6, "little") + bytes((node_depth, inner_size)) + bytes(14 if big else 0)
        self = object.__new__(cls)
        self._h, self.digest_size = _hash.blake2(big, size, p + salt.ljust(cls.SALT_SIZE, b"\0") + person.ljust(cls.PERSON_SIZE, b"\0"), key, last_node), size
        self.update(data)
        return self

    def __init__(self, *args, **kwargs): pass

    def copy(self):
        h = object.__new__(type(self))
        h._h, h.digest_size = _hash.copy(self._h), self.digest_size
        return h


class blake2b(_Blake2):
    __module__ = "_blake2"
    name, block_size, SALT_SIZE, PERSON_SIZE, MAX_KEY_SIZE, MAX_DIGEST_SIZE = "blake2b", 128, 16, 16, 64, 64


class blake2s(_Blake2):
    __module__ = "_blake2"
    name, block_size, SALT_SIZE, PERSON_SIZE, MAX_KEY_SIZE, MAX_DIGEST_SIZE = "blake2s", 64, 8, 8, 32, 32


def pbkdf2_hmac(hash_name, password, salt, iterations, dklen=None):
    if iterations < 1:
        raise ValueError("iteration value must be great than 0.")
    password, salt = _viper.buffer(password), _viper.buffer(salt)
    try:
        size = new(hash_name)
    except ValueError as e:
        raise UnsupportedDigestmodError(*e.args) from None
    if dklen is not None and dklen < 1:
        raise ValueError("key length must be greater than 0.")
    return _hash.pbkdf2(size.name, password, salt, iterations, size.digest_size if dklen is None else dklen)


def scrypt(password, *, salt, n, r, p, maxmem=0, dklen=64):
    password, salt = _viper.buffer(password), _viper.buffer(salt)
    if n < 2 or n & (n - 1):
        raise ValueError("n must be a power of 2.")
    if maxmem < 0:
        raise ValueError(f"maxmem must be positive and smaller than {2 ** 31 - 1}")
    if r < 1 or p < 1 or 128 * n * r + 128 * r * p + 256 * r + 64 > (maxmem or 32 * 1024 * 1024):
        raise ValueError("Invalid parameter combination for n, r, p, maxmem.")
    if dklen < 1:
        raise ValueError(f"dklen must be greater than 0 and smaller than {2 ** 31 - 1}")
    return _hash.scrypt(password, salt, n, r, p, dklen)


def file_digest(fileobj, digest, /, *, _bufsize=2 ** 18):
    h = new(digest) if isinstance(digest, str) else digest()
    if hasattr(fileobj, "getbuffer"):
        h.update(fileobj.getbuffer())
        return h
    if not (hasattr(fileobj, "readinto") and hasattr(fileobj, "readable") and fileobj.readable()):
        raise ValueError(f"'{fileobj!r}' is not a file-like object in binary reading mode.")
    buf = bytearray(_bufsize)
    view = memoryview(buf)
    while size := fileobj.readinto(buf):
        h.update(view[:size])
    return h


def __get_builtin_constructor(name):
    n = name.lower()
    if n not in _SIZES and n not in ("blake2b", "blake2s"):
        raise ValueError("unsupported hash type " + name)
    return globals()[n]
