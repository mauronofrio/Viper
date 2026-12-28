import hashlib, io, zlib
def t(f):
    try: print(repr(f()))
    except Exception as e: print(type(e).__name__, e)
class A:
    def __bytes__(self): return b"abc"
    def __iter__(self): return iter([1, 2])
class B:
    def __bytes__(self): return "no"
class C(A): pass
class D(bytes):
    def __bytes__(self): return b"over"
class Buf:
    def __init__(self): self.d = bytearray(b"hello")
    def __buffer__(self, flags): return memoryview(self.d)
class N: pass
b = Buf()
for f in (lambda: bytes(A()), lambda: bytearray(A()), lambda: bytes(B()), lambda: bytes(C()), lambda: bytes(D(b"x")), lambda: bytes(b), lambda: bytearray(b), lambda: bytes(memoryview(b)), lambda: bytes(N()),
          lambda: b"".join([b, b"!"]), lambda: hashlib.md5(b).hexdigest(), lambda: zlib.crc32(b), lambda: io.BytesIO(b).read(), lambda: b"%b" % A(), lambda: bytes([1, 2]), lambda: bytes(3), lambda: bytes("a"), lambda: bytes("a", "utf8"), lambda: b"x" + b): t(f)
