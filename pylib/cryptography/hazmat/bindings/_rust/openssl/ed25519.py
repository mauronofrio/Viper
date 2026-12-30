from cryptography.hazmat.bindings._rust.openssl import _raw


class Ed25519PublicKey(_raw.RawPublic):
    __slots__ = ()
    _kind = "ED25519"

    def verify(self, signature, data): _raw.verify(self, signature, data)


class Ed25519PrivateKey(_raw.RawPrivate):
    __slots__ = ()
    _kind, _other = "ED25519", Ed25519PublicKey

    def sign(self, data): return _raw.sign(self, data)


def _private(kind, h, curve=None, skip=False): return Ed25519PrivateKey.new(h)


def _public(kind, h, curve=None): return Ed25519PublicKey.new(h)


def generate_key(): return Ed25519PrivateKey.generate()


def from_private_bytes(data): return Ed25519PrivateKey.load(data, "An Ed25519 private key is 32 bytes long")


def from_public_bytes(data): return Ed25519PublicKey.load(data, "An Ed25519 public key is 32 bytes long")
