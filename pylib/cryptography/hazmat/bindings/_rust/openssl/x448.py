from cryptography.hazmat.bindings._rust.openssl import _raw


class X448PublicKey(_raw.RawPublic):
    __slots__ = ()
    _kind, _ssh = "X448", False


class X448PrivateKey(_raw.RawPrivate):
    __slots__ = ()
    _kind, _ssh, _other = "X448", False, X448PublicKey

    def exchange(self, peer_public_key): return _raw.exchange(self, peer_public_key, X448PublicKey)


def _private(kind, h, curve=None, skip=False): return X448PrivateKey.new(h)


def _public(kind, h, curve=None): return X448PublicKey.new(h)


def generate_key(): return X448PrivateKey.generate()


def from_private_bytes(data): return X448PrivateKey.load(data, "An X448 private key is 56 bytes long: ")


def from_public_bytes(data): return X448PublicKey.load(data, "An X448 public key is 32 bytes long")
