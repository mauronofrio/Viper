"""The compiled half of bcrypt."""
import sys

import _bcryptrt

__author__ = "The Python Cryptographic Authority developers"
__copyright__ = "Copyright 2013-2025 The Python Cryptographic Authority developers"
__email__ = "cryptography-dev@python.org"
__license__ = "Apache License, Version 2.0"
__summary__ = "Modern(-ish) password hashing for your software and your servers"
__title__ = "bcrypt"
__uri__ = "https://github.com/pyca/bcrypt/"
__version_ex__ = "0"            # the compiler writes that of the package installed

_DIGITS = "./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def _wrong(e, name):
    e.add_note(f"while processing '{name}'")
    return e


def _bytes(x, name):
    if not isinstance(x, bytes):
        raise _wrong(TypeError(f"'{type(x).__name__}' object is not an instance of 'bytes'"), name)
    return x


def _number(x, name, bits):
    if not hasattr(type(x), "__index__"):
        raise _wrong(TypeError(f"'{type(x).__name__}' object cannot be interpreted as an integer"), name)
    n = x.__index__()
    if n < 0:
        raise _wrong(OverflowError("can't convert negative int to unsigned" if bits == 64 else "number too small to fit in target type"), name)
    if n >> bits:
        raise _wrong(OverflowError("int too big to convert" if bits == 64 else "number too large to fit in target type"), name)
    return n


def _encode(b):
    n = int.from_bytes(b, "big") << -len(b) * 8 % 6
    size = -(-len(b) * 8 // 6)
    return "".join([_DIGITS[n >> 6 * (size - 1 - i) & 63] for i in range(size)])


def _salt(b):
    """The cost, the salt and the part with the version, or an error."""
    p = b.split(b"$")
    if len(p) >= 4 and not p[0] and p[1] in (b"2y", b"2b", b"2a", b"2x") and p[2].removeprefix(b"+").isdigit():
        cost, text = int(p[2]), p[3][:22].decode("latin-1")
        n = 0
        for c in text:
            k = _DIGITS.find(c)
            if k < 0:
                break
            n = n << 6 | k
        else:
            if len(text) == 22 and not n & 15 and 4 <= cost <= 31:
                return cost, (n >> 4).to_bytes(16, "big"), p[1].decode()
    raise ValueError("Invalid salt")


def gensalt(rounds=12, prefix=b"2b"):
    import os
    rounds = _number(rounds, "rounds", 16)
    if _bytes(prefix, "prefix") not in (b"2a", b"2b"):
        raise ValueError("Supported prefixes are b'2a' or b'2b'")
    if not 4 <= rounds <= 31:
        raise ValueError("Invalid rounds")
    return f"${prefix.decode()}${rounds:02d}${_encode(os.urandom(16))}".encode()


def hashpw(password, salt):
    _bytes(password, "password")
    _bytes(salt, "salt")
    if len(password) > 72 and int(__version_ex__.split(".")[0]) >= 5:
        raise ValueError("password cannot be longer than 72 bytes, truncate manually if necessary (e.g. my_password[:72])")
    cost, b, version = _salt(salt)
    return f"${version}${cost:02d}${_encode(b)}{_encode(_bcryptrt.hash(password, b, cost)[:23])}".encode()


def checkpw(password, hashed_password):
    import hmac
    _bytes(password, "password")
    return hmac.compare_digest(hashpw(password, _bytes(hashed_password, "hashed_password")), hashed_password)


def kdf(password, salt, desired_key_bytes, rounds, ignore_few_rounds=False):
    from hashlib import sha512
    _bytes(password, "password")
    _bytes(salt, "salt")
    size, rounds = _number(desired_key_bytes, "desired_key_bytes", 64), _number(rounds, "rounds", 64 if sys.platform == "win32" and (rounds.__class__ is not int or rounds < 0) else 32)        # by way of a C long
    if not password or not salt:
        raise ValueError("password and salt must not be empty")
    if not 0 < size <= 512:
        raise ValueError("desired_key_bytes must be 1-512")
    if rounds < 1:
        raise ValueError("rounds must be 1 or more")
    if rounds < 50 and not ignore_few_rounds:
        import warnings
        warnings.warn(f"Warning: bcrypt.kdf() called with only {rounds} round(s). This few is not secure: the parameter is linear, like PBKDF2.", UserWarning, stacklevel=2)
    key, blocks, r = sha512(password).digest(), (size + 31) // 32, bytearray(size)
    for i in range(blocks):
        t = _bcryptrt.pbkdf(key, sha512(salt + (i + 1).to_bytes(4, "big")).digest())
        x = int.from_bytes(t, "big")
        for _ in range(rounds - 1):
            t = _bcryptrt.pbkdf(key, sha512(t).digest())
            x ^= int.from_bytes(t, "big")
        part = r[i::blocks]
        r[i::blocks] = x.to_bytes(32, "big")[:len(part)]
    return bytes(r)
