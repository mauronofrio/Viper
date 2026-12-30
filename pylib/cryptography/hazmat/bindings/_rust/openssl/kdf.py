import base64

import _crypt
from cryptography.hazmat.bindings._rust._args import apart, buf, exact, fill, finalized, number, room, unsupported
from cryptography.hazmat.bindings._rust.openssl.hashes import Hash, _name
from cryptography.hazmat.bindings._rust.openssl.hmac import HMAC


def _wrong(message="Keys do not match."):
    from cryptography.exceptions import InvalidKey
    return InvalidKey(message)


class _Kdf:
    """Makes one key, once; _make does the work."""
    __slots__ = ("_length", "_used")

    def derive(self, key_material): return self._once(buf(key_material, "key_material"), None)

    def derive_into(self, key_material, buffer):
        k, m = buf(key_material, "key_material"), room(buffer)
        apart(key_material, m)
        return fill(m, self._once(k, m), self._length)

    def _once(self, key, m):
        if self._used:
            raise finalized()
        self._used = True
        if m is not None and len(m) != self._length:
            raise ValueError(f"buffer must be {self._length} bytes")
        return self._make(key)

    def verify(self, key_material, expected_key):
        k, e = buf(key_material, "key_material"), buf(expected_key, "expected_key")
        if not _crypt.same(self.derive(k), e):
            raise _wrong()


class PBKDF2HMAC(_Kdf):
    __module__ = "cryptography.hazmat.primitives.kdf.pbkdf2"
    __slots__ = ("_md", "_salt", "_iterations")

    def __init__(self, algorithm, length, salt, iterations, backend=None):
        self._length, self._salt, self._iterations, self._used = number(length, "length"), exact(salt, "salt"), number(iterations, "iterations"), False
        if iterations < 1:
            raise ValueError("iterations must be greater than or equal to 1.")
        self._md = _name(algorithm)

    def _make(self, key): return _crypt.pbkdf2(self._md, key, self._salt, self._iterations, self._length)


class Scrypt(_Kdf):
    __module__ = "cryptography.hazmat.primitives.kdf.scrypt"
    __slots__ = ("_salt", "_n", "_r", "_p")

    def __init__(self, salt, length, n, r, p, backend=None):
        self._salt, self._length, self._n, self._r, self._p, self._used = exact(salt, "salt"), number(length, "length"), number(n, "n"), number(r, "r"), number(p, "p"), False
        if n < 2 or n & n - 1:
            raise ValueError("n must be greater than 1 and be a power of 2.")
        if r < 1:
            raise ValueError("r must be greater than or equal to 1.")
        if p < 1:
            raise ValueError("p must be greater than or equal to 1.")

    def _make(self, key):
        k = _crypt.scrypt(key, self._salt, self._n, self._r, self._p, self._length)
        if k is None:
            raise MemoryError(f"Not enough memory to derive key. These parameters require {128 * self._n * self._r // (1024 * 1024)}MB of memory.")
        return k


def _text(b): return base64.b64encode(b).rstrip(b"=").decode()


def _bytes(s, what):
    try:
        if "=" in s or len(s) % 4 == 1:
            raise ValueError
        r = base64.b64decode(s + "=" * (-len(s) % 4), validate=True)
        if _text(r) != s:
            raise ValueError
        return r
    except ValueError:
        raise _wrong(f"Invalid base64 {what} in PHC string.") from None


class _Argon2(_Kdf):
    __module__ = "cryptography.hazmat.primitives.kdf.argon2"
    __slots__ = ("_salt", "_iterations", "_lanes", "_memory", "_ad", "_secret")

    def __init__(self, salt, length, iterations, lanes, memory_cost, ad=None, secret=None):
        self._salt, self._length, self._iterations, self._lanes = exact(salt, "salt"), number(length, "length"), number(iterations, "iterations", 32), number(lanes, "lanes", 32)
        self._memory, self._ad, self._secret, self._used = number(memory_cost, "memory_cost", 32), exact(ad, "ad", none=True), exact(secret, "secret", none=True), False
        if _crypt.version()[0] < 0x30200000:
            raise unsupported("This version of OpenSSL does not support argon2")
        if len(salt) < 8:
            raise ValueError("salt must be at least 8 bytes")
        if length < 4:
            raise ValueError("length must be greater than or equal to 4.")
        if iterations < 1:
            raise ValueError("iterations must be greater than or equal to 1.")
        if lanes < 1:
            raise ValueError("lanes must be greater than or equal to 1.")
        if memory_cost // 8 < lanes:
            raise ValueError("memory_cost must be an integer >= 8 * lanes.")

    def _make(self, key):
        k = _crypt.argon2(type(self).__name__.upper(), key, self._salt, self._ad, self._secret, self._iterations, self._lanes, self._memory, self._length)
        if k is None:
            raise MemoryError(f"Not enough memory to derive key. These parameters require {self._memory}KiB of memory.")
        return k

    def derive_phc_encoded(self, key_material):
        k = self.derive(key_material)
        return f"${type(self).__name__.lower()}$v=19$m={self._memory},t={self._iterations},p={self._lanes}${_text(self._salt)}${_text(k)}"

    @classmethod
    def _verify(cls, key_material, phc_encoded, secret):
        key_material = buf(key_material, "key_material")
        parts = exact(phc_encoded, "phc_encoded", str).split("$")
        exact(secret, "secret", none=True)
        if len(parts) != 6 or parts[0] or parts[1] not in ("argon2d", "argon2i", "argon2id"):
            raise _wrong("Invalid PHC string format.")
        if parts[1] != cls.__name__.lower():
            raise _wrong(f"Incorrect variant in PHC string, did you mean to use {parts[1].capitalize()}?")
        if parts[2] != "v=19":
            raise _wrong("Invalid version in PHC string.")
        p = parts[3].split(",")
        if len(p) != 3:
            raise _wrong("Invalid parameters in PHC string.")
        if not (p[0].startswith("m=") and p[1].startswith("t=") and p[2].startswith("p=")):
            raise _wrong("Parameters must be in order: m, t, p.")
        n = []
        for x, what in zip(p, ("memory cost", "iterations", "parallelism")):
            d = x[2:].removeprefix("+")
            if not (d.isascii() and d.isdigit()) or int(d) >> 32:
                raise _wrong(f"Invalid {what} in PHC string.")
            n.append(int(d))
        salt, k = _bytes(parts[4], "salt"), _bytes(parts[5], "hash")
        if not _crypt.same(cls(salt, len(k), n[1], n[2], n[0], None, secret).derive(key_material), k):
            raise _wrong()


class Argon2d(_Argon2):
    __module__ = "cryptography.hazmat.primitives.kdf.argon2"
    __slots__ = ()

    @staticmethod
    def verify_phc_encoded(key_material, phc_encoded, secret=None): Argon2d._verify(key_material, phc_encoded, secret)


class Argon2i(_Argon2):
    __module__ = "cryptography.hazmat.primitives.kdf.argon2"
    __slots__ = ()

    @staticmethod
    def verify_phc_encoded(key_material, phc_encoded, secret=None): Argon2i._verify(key_material, phc_encoded, secret)


class Argon2id(_Argon2):
    __module__ = "cryptography.hazmat.primitives.kdf.argon2"
    __slots__ = ()

    @staticmethod
    def verify_phc_encoded(key_material, phc_encoded, secret=None): Argon2id._verify(key_material, phc_encoded, secret)


def _mac(key, algorithm, *parts):
    h = HMAC(key, algorithm)
    for p in parts:
        h.update(p)
    return h.finalize()


def _hash(algorithm, *parts):
    h = Hash(algorithm)
    for p in parts:
        h.update(p)
    return h.finalize()


def _extract(algorithm, salt, key): return _mac(bytes(algorithm.digest_size) if salt is None else salt, algorithm, key)


def _expand(algorithm, key, info, length):
    r, block, i = [], b"", 0
    while i * algorithm.digest_size < length:
        i += 1
        block = _mac(key, algorithm, block, info, bytes([i]))
        r.append(block)
    return b"".join(r)[:length]


def _at_most(algorithm, length):
    n = 255 * algorithm.digest_size
    if n >> 64:
        raise ValueError("Digest size too large, would cause overflow in max length calculation")
    if length > n:
        raise ValueError(f"Cannot derive keys larger than {n} octets.")


class HKDF(_Kdf):
    __module__ = "cryptography.hazmat.primitives.kdf.hkdf"
    __slots__ = ("_algorithm", "_salt", "_info")

    def __init__(self, algorithm, length, salt=None, info=None, backend=None):
        self._length, self._salt, self._info, self._used = number(length, "length"), exact(salt, "salt", none=True), exact(info, "info", none=True), False
        self._algorithm = algorithm
        _at_most(algorithm, length)

    @staticmethod
    def extract(algorithm, salt, key_material): return _extract(algorithm, exact(salt, "salt", none=True), buf(key_material, "key_material"))

    def _extract(self, key_material): return _extract(self._algorithm, self._salt, buf(key_material, "key_material"))

    def _make(self, key): return _expand(self._algorithm, _extract(self._algorithm, self._salt, key), self._info or b"", self._length)


class HKDFExpand(_Kdf):
    __module__ = "cryptography.hazmat.primitives.kdf.hkdf"
    __slots__ = ("_algorithm", "_info")

    def __init__(self, algorithm, length, info, backend=None):
        self._length, self._info, self._used = number(length, "length"), exact(info, "info", none=True) or b"", False
        self._algorithm = algorithm
        _at_most(algorithm, length)

    def _make(self, key): return _expand(self._algorithm, key, self._info, self._length)


class _Counted(_Kdf):
    """Blocks of a hash of a counter, the key and something else."""
    __slots__ = ("_algorithm", "_info")

    def _start(self, algorithm, length, info, name):
        self._length, self._info, self._used = number(length, "length"), exact(info, name, none=True), False
        self._algorithm = algorithm
        n = algorithm.digest_size * 0xFFFFFFFF
        if length > n:
            raise ValueError(f"Cannot derive keys larger than {n} bits.")

    def _make(self, key):
        r = [self._block(i.to_bytes(4, "big"), key, self._info or b"") for i in range(1, -(-self._length // self._algorithm.digest_size) + 1)]
        return b"".join(r)[:self._length]


class X963KDF(_Counted):
    __module__ = "cryptography.hazmat.primitives.kdf.x963kdf"
    __slots__ = ()

    def __init__(self, algorithm, length, sharedinfo, backend=None): self._start(algorithm, length, sharedinfo, "sharedinfo")

    def _block(self, i, key, info): return _hash(self._algorithm, key, i, info)


class ConcatKDFHash(_Counted):
    __module__ = "cryptography.hazmat.primitives.kdf.concatkdf"
    __slots__ = ()

    def __init__(self, algorithm, length, otherinfo, backend=None): self._start(algorithm, length, otherinfo, "otherinfo")

    def _block(self, i, key, info): return _hash(self._algorithm, i, key, info)


class ConcatKDFHMAC(_Counted):
    __module__ = "cryptography.hazmat.primitives.kdf.concatkdf"
    __slots__ = ("_salt",)

    def __init__(self, algorithm, length, salt, otherinfo, backend=None):
        exact(salt, "salt", none=True)
        self._start(algorithm, length, otherinfo, "otherinfo")
        if algorithm.block_size is None:
            raise TypeError(f"{algorithm.name} is unsupported for ConcatKDF")
        self._salt = bytes(algorithm.block_size) if salt is None else salt

    def _block(self, i, key, info): return _mac(self._salt, self._algorithm, i, key, info)


class _Kbkdf(_Kdf):
    __slots__ = ("_algorithm", "_size", "_rlen", "_before", "_after")

    def _start(self, mode, length, rlen, llen, location, label, context, fixed, break_location):
        from cryptography.hazmat.primitives.kdf.kbkdf import CounterLocation, Mode
        self._length, self._rlen, self._used = number(length, "length"), number(rlen, "rlen"), False
        for v, n in ((llen, "llen"), (break_location, "break_location")):
            if v is not None:
                number(v, n)
        for v, n in ((label, "label"), (context, "context"), (fixed, "fixed")):
            exact(v, n, none=True)
        if not isinstance(mode, Mode):
            raise TypeError("mode must be of type Mode")
        if not isinstance(location, CounterLocation):
            raise TypeError("location must be of type CounterLocation")
        middle = location not in (CounterLocation.BeforeFixed, CounterLocation.AfterFixed)
        if middle and break_location is None:
            raise ValueError("Please specify a break_location")
        if break_location is not None and not middle:
            raise ValueError("break_location is ignored when location is not CounterLocation.MiddleFixed")
        if (label is not None or context is not None) and fixed is not None:
            raise ValueError("When supplying fixed data, label and context are ignored.")
        if not 1 <= rlen <= 4:
            raise ValueError("rlen must be between 1 and 4")
        if fixed is None and llen is None:
            raise ValueError("Please specify an llen")
        if llen == 0:
            raise ValueError("llen must be non-zero")
        self._before = location, break_location
        self._after = fixed, label or b"", context or b"", llen

    def _limit(self, size):
        self._size = size
        if -(-self._length // size) > (1 << 8 * self._rlen) - 1:
            raise ValueError("There are too many iterations.")

    def _make(self, key):
        from cryptography.hazmat.primitives.kdf.kbkdf import CounterLocation
        f, label, context, llen = self._after
        if f is None:
            f = label + b"\0" + context + (self._length * 8).to_bytes(llen, "big")
        where, at = self._before
        if where == CounterLocation.BeforeFixed:
            at = 0
        elif where == CounterLocation.AfterFixed:
            at = len(f)
        elif at > len(f):
            raise ValueError("break_location offset > len(fixed)")
        r = [self._block(key, f[:at] + i.to_bytes(self._rlen, "big") + f[at:]) for i in range(1, -(-self._length // self._size) + 1)]
        return b"".join(r)[:self._length]


class KBKDFHMAC(_Kbkdf):
    __module__ = "cryptography.hazmat.primitives.kdf.kbkdf"
    __slots__ = ()

    def __init__(self, algorithm, mode, length, rlen, llen, location, label, context, fixed, backend=None, *, break_location=None):
        self._start(mode, length, rlen, llen, location, label, context, fixed, break_location)
        _name(algorithm)
        self._algorithm = algorithm
        self._limit(algorithm.digest_size)

    def _block(self, key, data): return _mac(key, self._algorithm, data)


class KBKDFCMAC(_Kbkdf):
    __module__ = "cryptography.hazmat.primitives.kdf.kbkdf"
    __slots__ = ()

    def __init__(self, algorithm, mode, length, rlen, llen, location, label, context, fixed, backend=None, *, break_location=None):
        from cryptography.hazmat.primitives.ciphers import BlockCipherAlgorithm
        self._start(mode, length, rlen, llen, location, label, context, fixed, break_location)
        if not issubclass(exact(algorithm, None, type), BlockCipherAlgorithm):
            raise unsupported("Algorithm must be a block cipher.", "UNSUPPORTED_CIPHER")
        self._algorithm = algorithm
        self._limit(algorithm.block_size // 8)

    def _block(self, key, data):
        from cryptography.hazmat.bindings._rust.openssl.cmac import CMAC
        c = CMAC(self._algorithm(key))
        c.update(data)
        return c.finalize()
