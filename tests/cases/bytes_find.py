b = b"abcabcabc"
print(b.find(b"c", 3), b.find(b"c", -1), b.find(b"c", 0, 2), b.find(b"c", 3, 5), b.find(b"c", 3, 6), b.find(b"", 9), b.find(b"", 10), b.find(b"a", 100))
print(b.rfind(b"a"), b.rfind(b"a", 0, 6), b.rfind(b"a", 7), b.rfind(b"c", 0, -1), b.rfind(b"", 2, 5), b.find(98, 2), b.find(b"a", None, None))
print(b.index(b"b", 2), b.rindex(b"b", 0, 5), bytearray(b).find(b"ca", 3), b.count(b"a", 1), b.count(b"a", 1, 5))
print(b.startswith(b"b", 1), b.startswith((b"x", b"c"), 2), b.endswith(b"b", 0, 5), "perché no".startswith("é", 5), "perché no".endswith("é", 0, 6), "abc".startswith("", 3), "abc".startswith("", 4))
for f in (b.index, b.rindex):
    try: f(b"zz")
    except ValueError as e: print(e)
