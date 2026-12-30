from cryptography.hazmat.bindings._rust.openssl import _raw


class X25519PublicKey(_raw.RawPublic):
    __slots__ = ()
    _kind, _ssh = "X25519", False


class X25519PrivateKey(_raw.RawPrivate):
    __slots__ = ()
    _kind, _ssh, _other = "X25519", False, X25519PublicKey

    def exchange(self, peer_public_key): return _raw.exchange(self, peer_public_key, X25519PublicKey)


def _private(kind, h, curve=None, skip=False): return X25519PrivateKey.new(h)


def _public(kind, h, curve=None): return X25519PublicKey.new(h)


def generate_key(): return X25519PrivateKey.generate()


def from_private_bytes(data): return X25519PrivateKey.load(data, "An X25519 private key is 32 bytes long: ")


def from_public_bytes(data): return X25519PublicKey.load(data, "An X25519 public key is 32 bytes long")
