class O(dict): pass
class L(list): pass
class T(set): pass
class S(str): pass
o = O(a=1, b=2)
for f in (lambda: dict.get(o, "a"), lambda: dict.setdefault(o, "n", 5), lambda: dict.items(o), lambda: dict.keys(o), lambda: dict.copy(o), lambda: dict.update(o, c=5), lambda: dict.popitem(o), lambda: dict.pop(o, "a"), lambda: dict.pop(o, "a", 7), lambda: dict.clear(o), lambda: list.append(L(), 1), lambda: list.sort(L([2, 1])), lambda: list.index(L([1, 2]), 2), lambda: set.add(T(), 1), lambda: set.union(T([1]), [2]), lambda: str.upper(S("abc")), lambda: str.join(S(","), "ab"), lambda: str.split(S("a b"))):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
print(o)
for f in (lambda: dict.pop(5, 1), lambda: list.append((), 1), lambda: str.upper(5), lambda: set.add([], 1), lambda: str.join(5, "ab"), lambda: tuple.index([], 1), lambda: bytes.hex("a")):
    try: print(f())
    except TypeError as e: print("TypeError")
