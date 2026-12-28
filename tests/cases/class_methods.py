class D(dict): pass
class F(float): pass
class B(bytes): pass
class I(int): pass
for f in (lambda: type(D.fromkeys("ab", 1)), lambda: dict.fromkeys("ab"), lambda: {}.fromkeys([1]), lambda: {1: 2}.fromkeys([1]), lambda: D(a=1).fromkeys("ab"), lambda: type(F.fromhex("0x1p3")), lambda: type(B.fromhex("00")), lambda: bytearray.fromhex("00"), lambda: bytearray(b"1").fromhex("00"), lambda: b"1".fromhex("00"),
          lambda: type(I.from_bytes(b"12", "big")), lambda: (5).from_bytes(b"12", "big"), lambda: str.maketrans("a", "b"), lambda: "x".maketrans("a", "b"), lambda: float.fromhex("inf"), lambda: getattr(dict, "fromkeys")("a", 2), lambda: list(map(bytes.fromhex, ["00", "01"]))):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
for f in (lambda: "x".maketrans({"a": 1}), lambda: str.maketrans({"ab": 1}), lambda: str.maketrans("ab", "a"), lambda: b"".maketrans(b"a", b"b")[97], lambda: str.maketrans("a"), lambda: float.fromhex("10"), lambda: float.fromhex(" -0x1.8p1 "), lambda: float.fromhex("zz"), lambda: float.fromhex("1p99999"), lambda: float.fromhex("-inf"),
          lambda: dict.fromkeys(), lambda: int.from_bytes(b"\xff", "big", signed=True), lambda: int.from_bytes([1, 2], byteorder="little"), lambda: (255).to_bytes(2, "big"), lambda: True.from_bytes(b"\1", "big")):
    try: print(f())
    except Exception as e: print(type(e).__name__)
