b = bytearray([1]) * 4; b[1] = 7; b[2:3] = b"xy"; print(b, type(b), 2 * bytearray(b"a"))
for x in (b + b"q", b[1:3], b[::2], b.copy(), b.upper(), b.replace(b"x", b"-"), b.strip(), b.ljust(8, b".") if hasattr(b, "ljust") else b, bytearray(b"a,b").split(b","), b"q" + b, b.lstrip(b"\x01")): print(type(x).__name__, x)
s = bytearray(b"\x00\x01") * 6; s[4::2] = bytes(4); print(s); s[0:4:2] = b"AB"; print(s); del s[::3]; print(s)
c = b; c += b"zz"; print(b is c, b); c *= 2; print(b is c, len(b)); print(bytearray(b"ab") == b"ab", b"ab" == bytearray(b"ab"), bytearray(b"%d") % 3)
try: s[0:4:2] = b"A"
except ValueError as e: print(e)
