import types, collections, copy
def t(n, f):
    try: print(n, "->", repr(f()))
    except Exception as e: print(n, "ERR", type(e).__name__, e)
t("ga", lambda: [list[int], dict[str, list[int]], tuple[int, ...], tuple[()], type[int], frozenset[bytes], tuple[None, "x"], list[[int, str]], collections.deque[int], collections.OrderedDict[str, int]])
t("or", lambda: [int | str, int | None, None | int, int | list[int], list[int] | None, int | str | int, (int | str) | (str | bytes), int | int])
t("types", lambda: [type(list[int]), type(int | str), types.GenericAlias is type(list[int]), isinstance(int | str, types.UnionType), isinstance(list[int], type), types.GenericAlias(list, int), types.GenericAlias(dict, (str, int)).__args__])
t("attrs", lambda: [list[int].__origin__, dict[str, int].__args__, list[int].__parameters__, (int | str).__args__, list[int].__name__, list[int].__module__, list[int].append.__name__, list[int].__class__])
t("eq", lambda: [list[int] == list[int], list[int] == list[str], list[int] == list, int | str == str | int, (int | str) == (str | int), hash(int | str) == hash(str | int), hash(list[int]) == hash(list[int]), len({list[int]: 1, list[int]: 2}), (int | str) != (int | bytes)])
t("call", lambda: [list[int]("ab"), dict[str, int](a=1), collections.defaultdict[str, list](list)])
t("isor", lambda: [isinstance(1, int | str), isinstance(None, int | None), isinstance(1.5, int | str), issubclass(bool, int | str), issubclass(float, int | None)])
for f in (lambda: isinstance([], list[int]), lambda: issubclass(list, list[int]), lambda: isinstance(1, int | list[int]), lambda: isinstance(1, None), lambda: int | 1, lambda: "x" | int, lambda: None | None, lambda: int[str], lambda: list[int][str], lambda: isinstance(1, (int, None)), lambda: isinstance("", (int, None)), lambda: types.UnionType()): t("err", f)
class A:
    def __class_getitem__(cls, k): return (cls.__name__, k)
class A2(A): pass
class N: pass
class M(type):
    def __getitem__(cls, k): return "meta", k
    def __or__(cls, o): return "or"
class W(metaclass=M): pass
t("cgi", lambda: [A[3], A2[1, 2], W[1], W | int, list[N], N | None]); t("no", lambda: N[1])
class B(list[int]): pass
t("B", lambda: [B.__bases__, B.__mro__, B.__orig_bases__, B([1, 2])])
class E:
    def __mro_entries__(self, bases): return (dict, N)
class D(E()): pass
t("D", lambda: [D.__bases__, D(a=1)])
class O:
    def __init__(self, *a): self.a = a
OA = types.GenericAlias(O, (int,)); o = OA(1, 2); t("orig_class", lambda: [o.a, o.__orig_class__ == OA])
t("unpack", lambda: [tuple[int, *tuple[str, bytes]], [*tuple[int, ...]][0], list(tuple[int, str])[0].__unpacked__])
x = 5 | 2; print(x, {1} | {2}, {"a": 1} | {"b": 2}, True | False)
t("copy", lambda: copy.copy(list[int]) == list[int])
