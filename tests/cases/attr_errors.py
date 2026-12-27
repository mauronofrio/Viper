for o in ([], None, "a", 1.5, 1, 2 ** 80, {}, True, (1,), b"x"):
    for m in ("bit_length", "hex", "to_bytes", "append", "items", "is_integer", "strip", "from_bytes", "real", "nope"):
        print(type(o).__name__, m, hasattr(o, m), end="; ")
    print()
def t(f):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)
t(lambda: [].bit_length()); t(lambda: None.hex()); t(lambda: (1.5).bit_length()); t(lambda: "a".append(1)); t(lambda: (1).append)
class Q(dict):
    def __missing__(s, b): s[b] = b * 2; return b * 2
q = Q(); print(q.__getitem__(4), q[5], q.get(9), q)
print(dict.__repr__ is dict.__repr__, dict.__repr__ is list.__repr__, {list.__repr__: 1}.get(list.__repr__), Q.__repr__ is dict.__repr__, dict.__repr__({1: 2}), str.upper("a"), str.upper is str.upper)
class Str(str): pass
s = Str("a-b"); print("-".join([s, Str("c")]), s.split("-"), "a-b" == s, {s: 1}["a-b"], "x".replace("x", s), s in "za-bz", "%s" % s, f"{s:>5}", int(Str("5")), open.__name__)
import re, json, os.path
print(re.sub("a", Str("q"), s), json.dumps({s: s}), os.path.join(s, "z").replace("\\", "/"), sorted([s, "a"]), s + "k", len(s), s[0], isinstance(s.upper(), Str))
