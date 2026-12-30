from cryptography.hazmat.bindings._rust.openssl import _raw


class Ed448PublicKey(_raw.RawPublic):
    __slots__ = ()
    _kind = "ED448"

    def verify(self, signature, data): _raw.verify(self, signature, data)


class Ed448PrivateKey(_raw.RawPrivate):
    __slots__ = ()
    _kind, _other = "ED448", Ed448PublicKey

    def sign(self, data): return _raw.sign(self, data)


def _private(kind, h, curve=None, skip=False): return Ed448PrivateKey.new(h)


def _public(kind, h, curve=None): return Ed448PublicKey.new(h)


def generate_key(): return Ed448PrivateKey.generate()


def from_private_bytes(data): return Ed448PrivateKey.load(data, "An Ed448 private key is 57 bytes long")


def from_public_bytes(data): return Ed448PublicKey.load(data, "An Ed448 public key is 57 bytes long")
