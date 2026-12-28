import json, json.decoder, json.encoder, enum, collections, math, struct, io
from json import JSONDecodeError
T = ['{"a": [1, 2.5, -0, 1e5, true, false, null, "x\\u00e9\\n\\ud83d\\ude00"], "b": {}}', ' [ ] ', '"è€😀"', '12345678901234567890123', '-1.5E-3', 'NaN', '[Infinity, -Infinity]', '"\\ud800"', '{"k":1,"k":2}', '1.0', '-0.0', '01', '[1,]', '{"a":1,}', '{"a" 1}', '{a:1}', '[1 2]', '"abc', '"a\nb"', '"\\x"', '"\\u12"', '', '   ', 'nul', '[1, 2', '{"a":', '{"è": bad}', '1 2', '-', '[-]', '{"a": 1 "b"}', '{,}', '[tru]', '"\\', '1.', '.5', '1e', '{"a"', '["è", x]']
for t in T:
    try: print(repr(json.loads(t)))
    except JSONDecodeError as e: print(type(e).__name__, e, e.pos, e.lineno, e.colno)
print(json.loads('{"a": 1, "b": [1.5, NaN]}', object_hook=lambda d: sorted(d), parse_float=str, parse_int=lambda s: s + "!", parse_constant=lambda s: "C" + s), json.loads('{"a": 1, "a": 2}', object_pairs_hook=lambda p: p), json.loads(b'\xef\xbb\xbf[1]' if False else b'[1]'), json.loads("[1]".encode("utf-16")), json.loads('"a\tb"', strict=False))
class I(int): pass
class C(enum.IntEnum): R = 1
class S(str): pass
class F(float):
    def __repr__(self): return "F!"
O = {"s": "a\"\\/\b\f\n\r\t\x01\x7fè€😀", "n": [1, -2.5, 1e100, 10 ** 30, True, None, float("inf")], 1: 1, 2.5: 2, None: 3, True: 4, "t": (1, (2,)), "e": [[], {}, ()], "i": I(5), "c": C.R, "S": S("sub"), "f": F(1.5), "od": collections.OrderedDict(b=1, a=2), "cnt": collections.Counter("aab")}
print(json.dumps(O)); print(json.dumps(O, ensure_ascii=False)); print(json.dumps(O, indent=2)); print(json.dumps({"b": 1, "a": [1, {"d": 0, "c": 1}]}, sort_keys=True, separators=(",", ":"))); print(json.dumps([1, [2, {}]], indent="\t"), json.dumps({}, indent=4), json.dumps([], indent=1))
class X:
    def __init__(self, v): self.v = v
print(json.dumps([X(1), {"k": X([X(2)])}], default=lambda o: {"X": o.v}), json.dumps({(1, 2): 1, "a": 2}, skipkeys=True))
def bad(f):
    try: print(f())
    except (TypeError, ValueError, RecursionError) as e: print(type(e).__name__, e)
l = []; l.append(l); d = {}; d["d"] = [d]
for f in (lambda: json.dumps(X(1)), lambda: json.dumps({(1,): 2}), lambda: json.dumps(l), lambda: json.dumps(d), lambda: json.dumps(math.nan, allow_nan=False), lambda: json.dumps({1, 2}), lambda: json.loads(5), lambda: json.dumps({1: 1, "a": 2}, sort_keys=True), lambda: json.loads("\ufeff1"), lambda: json.dumps(b"x")): bad(f)
class Enc(json.JSONEncoder):
    def default(self, o): return sorted(o) if isinstance(o, set) else super().default(o)
print(json.dumps({"s": {3, 1}}, cls=Enc), Enc(indent=1).encode([{2}])); bad(lambda: json.dumps(X(1), cls=Enc)); print(list(json.JSONEncoder().iterencode([1, {"a": 2}])))
dec = json.JSONDecoder(); print(dec.raw_decode('[1, 2] tail'), dec.raw_decode('xx {"a": 1}', 3)); print(json.decoder.scanstring('abc"d', 0), json.encoder.encode_basestring_ascii("é"))
f = io.StringIO(); json.dump({"a": [1, 2]}, f); f.seek(0); print(json.load(f)); print(len(json.dumps(json.loads("[" * 500 + "]" * 500))))
for fm, a in (("<bBhHiIqQ", (-1, 255, -2, 65535, -3, 2 ** 32 - 1, -4, 2 ** 64 - 1)), (">hId", (-5, 7, 2.5)), ("=ef?c3s5p", (1.5, 0.1, True, b"z", b"ab", b"abc")), ("@bi", (1, 2)), ("!2H", (1, 2))): p = struct.pack(fm, *a); print(p, struct.unpack(fm, p), struct.calcsize(fm))
def serr(f):
    try: f()
    except (struct.error, OverflowError, TypeError) as e: print(type(e).__name__, e)
for f in (lambda: struct.pack("<b", 200), lambda: struct.pack("<H", -1), lambda: struct.pack("<i", "x"), lambda: struct.pack("<f", 1e300), lambda: struct.unpack("<i", b"abc"), lambda: struct.pack("<2i", 1), lambda: struct.pack("<z", 1)): serr(f)
b = bytearray(10); struct.pack_into("<HH", b, 3, 1, 2); print(b, struct.unpack_from("<H", b, 3), struct.unpack_from("<H", memoryview(b), 5), list(struct.iter_unpack("<H", b"\1\0\2\0")), struct.Struct("<I").size)
