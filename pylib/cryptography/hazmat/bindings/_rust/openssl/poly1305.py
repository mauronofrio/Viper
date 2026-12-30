import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact
from cryptography.hazmat.bindings._rust.openssl._mac import Mac


class Poly1305(Mac):
    __slots__ = ()
    _wrong = "Value did not match computed tag."

    def __init__(self, key):
        self._c = _crypt.mac("POLY1305", None, buf(key, "key"))
        if self._c is None:
            raise ValueError("A poly1305 key is 32 bytes long")

    def verify(self, tag): super().verify(exact(tag, "signature"))

    @staticmethod
    def generate_tag(key, data):
        p = Poly1305(key)
        p.update(data)
        return p.finalize()

    @staticmethod
    def verify_tag(key, data, tag):
        exact(tag, "tag")
        p = Poly1305(key)
        p.update(data)
        p.verify(tag)
