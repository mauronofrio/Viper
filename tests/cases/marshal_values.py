import io
import marshal
import math

s = "shared" * 3
values = [None, True, False, ..., StopIteration, 0, -1, 2**31 - 1, -2**31, 2**31, -2**31 - 1, 2**200, -3**100, 0.0, -0.0, 1.5, math.inf, 1e300, 1 + 2j, "", "abc", "é€😀", "\ud800", "x" * 300,
          b"", b"\0\xff" * 9, (), (1,), tuple(range(300)), [], [1, [2, [3]]], {}, {"a": 1, 2: (3, None)}, set(), {1, 2, 3}, frozenset("abc"), bytearray(b"ab"), memoryview(b"cd")]
for v in values:
    for ver in (0, 1, 2, 3, 4):
        r = marshal.loads(marshal.dumps(v, ver))
        want = bytes(v) if isinstance(v, (bytearray, memoryview)) else v
        if r != want or type(r) is not type(want) or repr(r) != repr(want) and not isinstance(v, (set, frozenset)):
            print("WRONG", v, ver, r)
for v in (None, ..., 2**40, "é€", b"ab", [], {}, 1.5, 7):
    print(marshal.dumps(v, 2))
r = marshal.loads(marshal.dumps([s, s, (s,)]))
print(r[0] is r[1], r[2][0] is r[0])
loop = [1]
loop.append(loop)
r = marshal.loads(marshal.dumps(loop))
print(r[1] is r, len(r))
print(marshal.loads(b"\xe9\x01\x00\x00\x00"), marshal.loads(b"[\x02\x00\x00\x00\xe9\x05\x00\x00\x00r\x00\x00\x00\x00"), marshal.loads(b"\xa9\x02\xda\x01a\xda\x01b"), marshal.loads(b"f\x031.5"), marshal.loads(b"i\1\0\0\0rest"))
for bad in (b"", b"i\1", b"?", b"r\0\0\0\0", b"(\xff\xff\xff\xff", b"[\1\0\0\0", b"[\1\0\0\x000", b"0", b"s\5\0\0\0ab", b"l\1\0\0\0\0\x90", b"l\1\0\0\0\0\0", "text", 5):
    try:
        print(marshal.loads(bad))
    except Exception as e:
        print(type(e).__name__, e)


class C: pass


for bad in (C(), [C()], int, len, {1: C()}, range(3), type("I", (int,), {})(4)):
    try:
        print(marshal.dumps(bad))
    except Exception as e:
        print(type(e).__name__, e)
deep = []
for _ in range(5000):
    deep = [deep]
for f in (lambda: marshal.dumps(deep), lambda: marshal.loads(b"[\1\0\0\0" * 100000 + b"N")):
    try:
        f()
    except Exception as e:
        print(type(e).__name__, e)
f = io.BytesIO()
marshal.dump([1, 2], f)
marshal.dump("next", f)
f.seek(0)
print(marshal.load(f), marshal.load(f), marshal.version)
try:
    marshal.load(io.StringIO("i"))
except TypeError as e:
    print(e)
try:
    marshal.load(f)
except EOFError as e:
    print("end", e)
