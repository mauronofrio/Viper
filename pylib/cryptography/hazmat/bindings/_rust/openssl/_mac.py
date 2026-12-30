import _crypt
from cryptography.hazmat.bindings._rust._args import buf, exact, finalized


class Mac:
    """What the message authentication codes have in common."""
    __slots__ = ("_c",)
    _wrong = "Signature did not match digest."

    def update(self, data):
        data = buf(data)
        if self._c is None:
            raise finalized()
        _crypt.mac_update(self._c, data)

    def finalize(self):
        c, self._c = self._c, None
        if c is None:
            raise finalized()
        return _crypt.mac_end(c)

    def verify(self, signature):
        exact(signature, "signature")
        if not _crypt.same(self.finalize(), signature):
            from cryptography.exceptions import InvalidSignature
            raise InvalidSignature(self._wrong)

    def _copied(self, r):
        if self._c is None:
            raise finalized()
        r._c = _crypt.mac_copy(self._c)
        return r
