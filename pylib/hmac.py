import hashlib


class HMAC:
    def __init__(self, key, msg=None, digestmod=""):
        if not digestmod:
            raise TypeError("Missing required argument 'digestmod'.")
        make = (lambda d=b"": hashlib.new(digestmod, d)) if isinstance(digestmod, str) else digestmod
        h = make()
        self.block_size, self.digest_size, self.name = h.block_size, h.digest_size, "hmac-" + h.name
        key = bytes(key)
        if len(key) > h.block_size:
            key = make(key).digest()
        key += b"\0" * (h.block_size - len(key))
        self._inner = make(bytes([b ^ 0x36 for b in key]))
        self._outer = make(bytes([b ^ 0x5C for b in key]))
        if msg is not None:
            self.update(msg)

    def update(self, msg): self._inner.update(msg)

    def digest(self):
        o = self._outer.copy()
        o.update(self._inner.digest())
        return o.digest()

    def hexdigest(self): return self.digest().hex()


def new(key, msg=None, digestmod=""): return HMAC(key, msg, digestmod)
def digest(key, msg, digest): return HMAC(key, msg, digest).digest()


def compare_digest(a, b):
    if isinstance(a, str):
        a, b = a.encode(), b.encode()
    r = len(a) ^ len(b)
    for x, y in zip(a, b):
        r |= x ^ y
    return r == 0
