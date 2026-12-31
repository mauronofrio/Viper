"""Names that values of the language do not have, asked again and again."""
class S(str): pass
class L(list): extra = 1
values = [None, True, 5, 2.5, "s", b"b", [1], (1,), {1: 2}, {1}, frozenset(), 10 ** 30, 1j, range(3), S("x"), L(), bytearray(b"x")]
names = ["__html__", "append", "upper", "__len__", "__index__", "real", "keys", "__name__", "__call__", "extra", "__dict__", "__iter__", "__hash__", "__float__", "imag", "decode", "__module__", "__contains__", "add", "__nothing__", "nothing"]
for n in ("__bool__", "__eq__", "__int__", "__add__", "__abs__", "__bool__", "__str__", "__format__"): print(n, hasattr(None, n))
for turn in range(3):
    seen = [[hasattr(v, n) for n in names] for v in values]
    if turn == 0: first = seen
    assert seen == first
for v, row in zip(values, first):
    print(type(v).__name__, [n for n, x in zip(names, row) if x])
for v in values:
    for n in ("nothing", "__html__"):
        assert getattr(v, n, 7) == 7
        try: getattr(v, n)
        except AttributeError as e: print(e, e.name, e.obj is v)
L.nothing = 3
S.__html__ = lambda self: "html"
print(L().nothing, hasattr([], "nothing"), S("a").__html__(), hasattr("a", "__html__"), hasattr([], "extra"), L().extra)
