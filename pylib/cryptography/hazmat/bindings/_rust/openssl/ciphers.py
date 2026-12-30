import _crypt
from cryptography.hazmat.bindings._rust._args import apart, buf, exact, finalized, openssl_failed, room, unsupported

_names = None


def _all():
    """The ciphers of OpenSSL by class of the algorithm, class of the mode and size of the key (None: any)."""
    from cryptography.hazmat.decrepit.ciphers import algorithms as old, modes as old_modes
    from cryptography.hazmat.primitives.ciphers import algorithms as new, modes
    r = {}

    def add(algorithm, name, sizes, kinds, cipher="{}"):
        for k in kinds.split():
            mode = type(None) if k == "-" else getattr(old_modes if k in ("OFB", "CFB", "CFB8") else modes, k)
            for s in sizes:
                r[algorithm, mode, s] = cipher.format(name.format(s), k)

    add(new.AES, "AES-{}", (128, 192, 256), "CBC OFB GCM CTR CFB8 CFB ECB", "{}-{}")
    r[new.AES, modes.XTS, 256], r[new.AES, modes.XTS, 512] = "AES-128-XTS", "AES-256-XTS"
    add(new.AES128, "AES-{}", (128,), "CBC OFB GCM CTR CFB8 CFB ECB", "{}-{}")
    add(new.AES256, "AES-{}", (256,), "CBC OFB GCM CTR CFB8 CFB ECB", "{}-{}")
    add(old.TripleDES, "DES-EDE3", (192,), "CBC ECB CFB8 CFB OFB", "{}-{}")
    add(old.Camellia, "CAMELLIA-{}", (128, 192, 256), "CBC ECB OFB CFB", "{}-{}")
    add(new.SM4, "SM4", (128,), "CBC CTR CFB OFB ECB GCM", "{}-{}")
    add(new.ChaCha20, "ChaCha20", (None,), "-")
    add(old.Blowfish, "BF", (None,), "CBC CFB OFB ECB", "{}-{}")
    add(old.SEED, "SEED", (128,), "CBC CFB OFB ECB", "{}-{}")
    add(old.CAST5, "CAST5", (None,), "CBC CFB OFB ECB", "{}-{}")
    add(old.IDEA, "IDEA", (128,), "CBC CFB OFB ECB", "{}-{}")
    add(old.ARC4, "RC4", (None,), "-")
    add(old._DES, "DES", (64,), "CBC", "{}-{}")
    add(old.RC2, "RC2", (128,), "CBC", "{}-{}")
    return r


def _cipher(algorithm, mode):
    """The name OpenSSL gives to an algorithm in a mode, or None. Those of its legacy half may not be there."""
    global _names
    if _names is None:
        _names = _all()
    k = type(algorithm)
    n = _names.get((k, mode, algorithm.key_size)) or _names.get((k, mode, None))
    return n if n and _crypt.has_cipher(n) else None


def cipher_supported(algorithm, mode): return _cipher(algorithm, type(mode)) is not None


class _Context:
    """A cipher at work."""
    __slots__ = ("c", "mode", "algorithm", "block")

    def __init__(self, algorithm, mode, encrypt):
        from cryptography.hazmat.primitives.ciphers import algorithms, modes
        n = _cipher(algorithm, type(mode))
        if n is None:
            raise unsupported(f"cipher {algorithm.name} in {mode.name if mode else mode} mode is not supported ", "UNSUPPORTED_CIPHER")
        if isinstance(mode, modes.ModeWithInitializationVector):
            iv = buf(mode.initialization_vector, None)
        elif isinstance(mode, modes.ModeWithTweak):
            iv = buf(mode.tweak, None)
        elif isinstance(mode, modes.ModeWithNonce):
            iv = buf(mode.nonce, None)
        elif isinstance(algorithm, algorithms.ChaCha20):
            iv = buf(algorithm.nonce, None)
        else:
            iv = None
        self.c = _crypt.cipher(n, encrypt, buf(algorithm.key, None), iv)
        if self.c is None:
            if isinstance(mode, modes.XTS):
                raise ValueError("In XTS mode duplicated keys are not allowed")
            openssl_failed([])
        self.mode, self.algorithm, self.block = mode, algorithm, _crypt.cipher_sizes(self.c)[0]

    def reset_nonce(self, nonce):
        from cryptography.hazmat.primitives.ciphers import algorithms, modes
        if not isinstance(self.mode, modes.ModeWithNonce) and not isinstance(self.algorithm, algorithms.ChaCha20):
            raise unsupported("This algorithm or mode does not support resetting the nonce.", "UNSUPPORTED_CIPHER")
        n = _crypt.cipher_sizes(self.c)[1]
        if len(nonce) != n:
            raise ValueError(f"Nonce must be {n} bytes long")
        _crypt.cipher_iv(self.c, nonce)

    def update(self, data):
        r = _crypt.cipher_update(self.c, data)
        if r is None:
            if getattr(self.mode, "name", None) == "XTS":
                raise ValueError("In XTS mode you must supply at least a full block in the first update call. For AES this is 16 bytes.")
            openssl_failed([])
        return r

    def update_into(self, data, m, source=b""):
        n = len(data) + self.block - 1
        if len(m) < n:
            raise ValueError(f"buffer must be at least {n} bytes for this payload")
        apart(source, m)
        r = self.update(data)
        m[:len(r)] = r
        return len(r)

    def finalize(self):
        r = _crypt.cipher_end(self.c)
        if r is None:
            from cryptography.exceptions import InvalidTag
            from cryptography.hazmat.primitives.ciphers.modes import ModeWithAuthenticationTag
            if isinstance(self.mode, ModeWithAuthenticationTag):
                raise InvalidTag
            raise ValueError("The length of the provided data is not a multiple of the block length.")
        return r


class _Public:
    __slots__ = ("_c", "_left")

    def _ctx(self):
        if self._c is None:
            raise finalized()
        return self._c

    def update(self, data):
        data = buf(data)
        self._count(len(data))
        return self._ctx().update(data)

    def update_into(self, data, buf_):
        given, m = buf(data), room(buf_)
        self._count(len(given))
        return self._ctx().update_into(given, m, data)

    def finalize(self):
        r = self._ctx().finalize()
        self._c = None
        return r


def _chacha_limit(nonce): return ((1 << 32) - int.from_bytes(nonce[:4], "little")) * 64


class CipherContext(_Public):
    __slots__ = ()

    def _count(self, n):
        if self._left is not None:
            if n > self._left:
                raise ValueError("Exceeded the maximum number of bytes that can be encrypted with ChaCha20 for this nonce. The 32-bit counter portion of the nonce would overflow.")
            self._left -= n

    def reset_nonce(self, nonce):
        nonce = buf(nonce, "nonce")
        self._ctx().reset_nonce(nonce)
        if self._left is not None:
            self._left = _chacha_limit(nonce)


class _Aead(_Public):
    __slots__ = ("_aad_left", "_updated")

    def _count(self, n):
        self._updated = True
        if n > self._left:
            raise ValueError("Exceeded maximum encrypted byte limit")
        self._left -= n

    def authenticate_additional_data(self, data):
        data = buf(data)
        c = self._ctx()
        if self._updated:
            from cryptography.exceptions import AlreadyUpdated
            raise AlreadyUpdated("Update has been called on this context.")
        if len(data) > self._aad_left:
            raise ValueError("Exceeded maximum AAD byte limit")
        self._aad_left -= len(data)
        _crypt.cipher_aad(c.c, data)

    def reset_nonce(self, nonce): self._ctx().reset_nonce(buf(nonce, "nonce"))


class AEADEncryptionContext(_Aead):
    __slots__ = ("_tag",)

    def finalize(self):
        c = self._ctx()
        r = c.finalize()
        self._tag = _crypt.cipher_tag(c.c)
        self._c = None
        return r

    @property
    def tag(self):
        if self._tag is None:
            from cryptography.exceptions import NotYetFinalized
            raise NotYetFinalized("You must finalize encryption before getting the tag.")
        return self._tag


class AEADDecryptionContext(_Aead):
    __slots__ = ()

    def finalize(self):
        if self._ctx().mode.tag is None:
            raise ValueError("Authentication tag must be provided when decrypting.")
        return super().finalize()

    def finalize_with_tag(self, tag):
        exact(tag, "tag")
        c = self._ctx()
        if c.mode.tag is not None:
            raise ValueError("Authentication tag must be provided only once.")
        if len(tag) < c.mode._min_tag_length:
            raise ValueError(f"Authentication tag must be {c.mode._min_tag_length} bytes or longer.")
        if len(tag) > 16:
            raise ValueError("Authentication tag cannot be more than 16 bytes.")
        _crypt.cipher_set_tag(c.c, tag)
        return super().finalize()


def _create(algorithm, mode, encrypt):
    from cryptography.hazmat.primitives.ciphers import algorithms
    from cryptography.hazmat.primitives.ciphers.modes import ModeWithAuthenticationTag
    left = _chacha_limit(buf(algorithm.nonce, None)) if isinstance(algorithm, algorithms.ChaCha20) else None
    c = _Context(algorithm, mode, encrypt)
    if isinstance(mode, ModeWithAuthenticationTag):
        r = object.__new__(AEADEncryptionContext if encrypt else AEADDecryptionContext)
        if encrypt:
            r._tag = None
        elif mode.tag is not None:
            _crypt.cipher_set_tag(c.c, mode.tag)
        r._updated, r._left, r._aad_left = False, mode._MAX_ENCRYPTED_BYTES, mode._MAX_AAD_BYTES
    else:
        r = object.__new__(CipherContext)
        r._left = left
    r._c = c
    return r


def create_encryption_ctx(algorithm, mode): return _create(algorithm, mode, True)


def create_decryption_ctx(algorithm, mode): return _create(algorithm, mode, False)


def _advance(ctx, n):
    if isinstance(ctx, _Aead):
        ctx._left -= n


def _advance_aad(ctx, n):
    if isinstance(ctx, _Aead):
        ctx._aad_left -= n
