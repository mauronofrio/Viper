# The arguments of the methods of built-in types: how many, of which type, and what the unusual ones do.
class Idx:
    def __init__(self, n): self.n = n
    def __index__(self): return self.n
class BadIdx:
    def __index__(self): raise ZeroDivisionError("bad index")
class SubStr(str): pass


def show(label, f):
    try: r = f()
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, type(r).__name__, r)


# how many
for obj, name, args in [("a", "upper", (1,)), ("a", "count", ()), ("a", "find", ("a", 1, 2, 3)), ("a", "zfill", ()), ("a", "split", (None, 1, 2)), ("a", "strip", (1, 2)), ("a", "join", ()),
                        (b"a", "hex", (1, 2, 3)), (b"a", "center", ()), (b"a", "translate", ()), (bytearray(b"a"), "append", ()), ([3, 1], "sort", (len,)), ([1], "index", ()), ([1], "count", ()),
                        ([1], "append", (1, 2)), ([1], "__reversed__", (1,)), ([1], "__mul__", ()), ([1], "__setitem__", ()), ([1], "__getitem__", ()), ((1,), "count", ()), ({}, "get", ()), ({}, "pop", ()),
                        ({}, "keys", (1,)), ({}, "update", (1, 2)), ({}, "__contains__", ()), ({1}, "add", ()), ({1}, "symmetric_difference", ()), ({1}, "symmetric_difference_update", ()),
                        (5, "bit_length", (1,)), (5, "bit_count", (1,)), (5, "to_bytes", (1, "big", 1)), (5, "__pow__", ()), (5, "__round__", (1, 2)), (5, "__trunc__", (1,)), (1.5, "hex", (1,)),
                        (1.5, "is_integer", (1,)), (1j, "conjugate", (1,)), (range(3), "index", ()), (range(3), "count", ()), (memoryview(b"a"), "tolist", (1,)), (memoryview(b"a"), "__enter__", (1,))]:
    show(f"{type(obj).__name__}.{name}{args if len not in args else '(len)'}:", lambda: getattr(obj, name)(*args))
show("keywords", lambda: "a".upper(x=1)); show("keywords", lambda: [].append(object=1)); show("keywords", lambda: {}.get(key=1))

# arguments that used to give a wrong result in silence
print(b"\xe9a".replace(b"", b"-"), bytearray(b"\xff\x00").replace(b"", b"."), b"aaa".replace(b"a", b"b", 2), "éa".replace("", "-"))
print(repr("é\tb".expandtabs(4)), repr("ab\r\tc".expandtabs(4)), b"a\r\tb\n\tc".expandtabs(3), repr("a\tb".expandtabs(0)))
print("".count("", 1), "".count(""), "abc".count("", 1), "abc".count("", 3), "abc".count("", 4), b"".count(b"", 1), "".find("", 1), "abc".rfind("", 1, 0))
print(b"hello".translate(None, delete=b"l"), b"hello".translate(bytes(range(256)), b"h"), bytearray(b"hello").translate(None, b"o"))
b = bytearray(b"ab-cd"); p = b.partition(b"-"); q = b.partition(b"+"); r = b.removeprefix(b"zz"); print(p, q, r, q[0] is b, r is b, [type(x).__name__ for x in q])
x = [3, 1, 2]; show("sort", lambda: x.sort(None)); print(x)
b = bytearray(b"ab"); show("extend", lambda: b.extend(5)); show("extend", lambda: b.extend([1, 300])); show("extend", lambda: b.extend(1.5)); print(b)
s = {1, 2, 3}; show("intersection_update", lambda: s.intersection_update([1], 5)); print(s); s.intersection_update([1, 2], [2, 3]); print(s); s.symmetric_difference_update([2, 9]); print(sorted(s))
print("ab" * Idx(2), [1] * Idx(2), (1,) * Idx(2), b"ab" * Idx(2), "ab".__mul__(Idx(2)), [1].__rmul__(Idx(3)), bytearray(b"a").__imul__(Idx(3)))

# which type
for label, f in {"split": lambda: "a".split(1), "strip": lambda: "a".strip(1), "count": lambda: "a".count(1), "center": lambda: "a".center("x"), "center2": lambda: "a".center(5, "xy"), "center3": lambda: b"a".center(5, None),
                 "replace": lambda: "a".replace(1, 2), "startswith": lambda: "a".startswith(1), "endswith": lambda: "a".endswith(("a", 1)), "startswith2": lambda: "a".startswith((1,)), "join": lambda: ",".join(5),
                 "join2": lambda: ",".join(["a", 5]), "join3": lambda: b",".join(["a"]), "join4": lambda: ",".join(slice(1)), "encode": lambda: "a".encode(None), "encode2": lambda: "a".encode(""), "encode3": lambda: "a".encode("ascii", 5),
                 "decode": lambda: b"a".decode(errors=None), "decode2": lambda: b"".decode("nothing"), "maketrans": lambda: str.maketrans("a", 1), "maketrans2": lambda: str.maketrans("a", "bc"), "zfill": lambda: "a".zfill("3"),
                 "subclass": lambda: "a".zfill(SubStr("3")), "bad": lambda: b"a".zfill(BadIdx()), "contains": lambda: BadIdx() in b"abc", "contains2": lambda: 300 in b"abc", "concat": lambda: b"a".__add__("x"),
                 "getitem": lambda: "a"["x"], "getitem2": lambda: bytearray(b"a")["x"], "getitem3": lambda: bytearray(b"a")[5], "getitem4": lambda: b"a"[5], "getitem5": lambda: [1][10 ** 30], "getitem6": lambda: range(3)[10 ** 30],
                 "getitem7": lambda: memoryview(b"a")[10 ** 30], "index": lambda: [1].index(1, None), "update": lambda: {}.update([5]), "update2": lambda: {}.update(["abc"]), "pop": lambda: {}.pop([]), "pop2": lambda: {1: 2}.pop([]),
                 "from_bytes": lambda: int.from_bytes(5, "big"), "from_bytes2": lambda: int.from_bytes(b"a", "middle"), "from_bytes3": lambda: int.from_bytes("a", "big"), "from_bytes4": lambda: int.from_bytes([1, 2], "big"),
                 "to_bytes": lambda: (5).to_bytes(1, "middle"), "to_bytes2": lambda: (5).to_bytes(-1), "to_bytes3": lambda: (200).to_bytes(1, signed=True), "to_bytes4": lambda: (-129).to_bytes(1, signed=True),
                 "to_bytes5": lambda: (-128).to_bytes(1, signed=True), "to_bytes6": lambda: (0).to_bytes(0), "to_bytes7": lambda: (-1).to_bytes(2, "little"), "round": lambda: (5).__round__(None), "round2": lambda: round(5, None),
                 "conjugate": lambda: True.conjugate(), "pow": lambda: (2).__pow__(3, 5), "pow2": lambda: (2).__rpow__(3, 5), "pow3": lambda: (2).__pow__(1.5), "pow4": lambda: (2).__pow__(3, 1.5), "pow5": lambda: (2.0).__pow__(3, 5),
                 "pow6": lambda: (1 + 2j) ** float("inf"), "format": lambda: format([], "5"), "format2": lambda: format(None, "x"), "format3": lambda: "a".__format__(None), "format4": lambda: format(memoryview(b"a"), "x"),
                 "fromhex": lambda: bytes.fromhex(None), "fromhex2": lambda: float.fromhex(5), "indices": lambda: slice(1, 5).indices(-1), "indices2": lambda: slice(1, None, 2).indices(10 ** 30), "indices3": lambda: slice(None, None, -(10 ** 30)).indices(10)}.items():
    show(label, f)
print(b"a".__eq__(memoryview(b"a")), b"a".__lt__(bytearray(b"b")), bytearray(b"a").__eq__(b"a"), b"%s" .__rmod__(b"x%s"), b"a" == memoryview(b"a"), b"a" < bytearray(b"b"), b"abc" % memoryview(b"x"))
x = [1, 2, 3]
for f in (lambda: x.__setitem__(slice(None, None, 0), 5), lambda: x.__setitem__(slice(0, 1), 5), lambda: x.__delitem__("a"), lambda: x.__setitem__("a", 5), lambda: x.__setitem__(slice(0, 3, 2), [1])): show("item", f)
print(x)
b = bytearray(b"abcdef")
for v in (None, 1, "a", 1.5, [300], [1, "a"], object, slice(1), (), [65, 66], memoryview(b"xyz"), bytearray(b"!")):
    show("slice", lambda: b.__setitem__(slice(1, 3), v)); show("step", lambda: b.__setitem__(slice(0, 4, 2), v))
print(b); b[1:3] = b; print(b); b[:] = (c for c in b"new"); print(b)
m = memoryview(b); show("export", lambda: b.__setitem__(slice(0, 1), [1, 2])); show("export", lambda: b.__setitem__(slice(0, 1), [66])); print(b); m.release(); b[0:1] = [1, 2]; print(b)
for v in (None, 1.5, 1j, [300], object(), -1, "a"): show("new", lambda: bytearray(v)); show("new", lambda: bytes(v))
