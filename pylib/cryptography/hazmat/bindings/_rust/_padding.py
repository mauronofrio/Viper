"""Padding of blocks: PKCS7 and ANSI X9.23."""
from cryptography.hazmat.bindings._rust._args import buf, finalized, number


class _Padding:
    __slots__ = ("_block", "_seen")

    def __init__(self, block_size): self._block, self._seen = number(block_size, "block_size") // 8, 0

    def update(self, data):
        if self._seen is None:
            raise finalized()
        b = buf(data, "buf")
        self._seen += len(b)
        return data

    def finalize(self):
        if self._seen is None:
            raise finalized()
        n = self._block - self._seen % self._block
        self._seen = None
        return self._pad(n)


class PKCS7PaddingContext(_Padding):
    __module__ = "cryptography.hazmat.bindings._rust"
    __slots__ = ()

    def _pad(self, n): return bytes([n]) * n


class ANSIX923PaddingContext(_Padding):
    __module__ = "cryptography.hazmat.bindings._rust"
    __slots__ = ()

    def _pad(self, n): return bytes(n - 1) + bytes([n])


class _Unpadding:
    __slots__ = ("_block", "_held")

    def __init__(self, block_size): self._block, self._held = number(block_size, "block_size") // 8, b""

    def update(self, data):
        if self._held is None:
            raise finalized()
        b = self._held + buf(data, "buf")
        n = max(len(b) // self._block - 1, 0) * self._block
        self._held = b[n:]
        return b[:n]

    def finalize(self):
        if self._held is None:
            raise finalized()
        b, self._held = self._held, None
        if len(b) != self._block:
            raise ValueError("Invalid padding bytes.")
        n, wrong = b[-1], 0                                  # the time does not depend on where the error is
        for i, x in enumerate(reversed(b)):
            wrong |= (i - n >> 8 & 255) & self._differs(i, n, x)
        if wrong | (n - 1 >> 8 & 1) | (len(b) - n >> 8 & 1):
            raise ValueError("Invalid padding bytes.")
        return b[:len(b) - n]


class PKCS7UnpaddingContext(_Unpadding):
    __module__ = "cryptography.hazmat.bindings._rust"
    __slots__ = ()

    def _differs(self, i, n, x): return n ^ x


class ANSIX923UnpaddingContext(_Unpadding):
    __module__ = "cryptography.hazmat.bindings._rust"
    __slots__ = ()

    def _differs(self, i, n, x): return x if i else 0
