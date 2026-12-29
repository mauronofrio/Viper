# Dictionaries that change while read, results that are subclasses, records of sys, arguments of str() and of the functions of sys.
import enum, sys, unicodedata


def t(f, *a, **k):
    try: print(repr(f(*a, **k))[:110])
    except BaseException as e: print(type(e).__name__, str(e)[:150])


def loop(view, change):
    d = {0: 0, 1: 1}; n = 0
    try:
        for x in view(d):
            n += 1; change(d)
            if n > 5: break
    except RuntimeError as e: print(n, e)
    else: print(n, "ok", d)
def same(d): d.pop(0, 0); d[0] = 0
def other(d): d.pop(1, 0); d[7] = 0
def more(d): d[len(d) + 5] = 1
def less(d): d.pop(1, None)
def value(d): d[0] = 5
def redo(d): d.clear(); d[0] = 1; d[1] = 2
for view in (iter, dict.keys, dict.values, dict.items, reversed, lambda d: reversed(d.items())):
    for change in (same, other, more, less, value, redo): loop(view, change)
s = {1, 2, 3}
try:
    for x in s: s.discard(x); s.add(x + 10)
except RuntimeError as e: print(e)
class U(str):
    def __repr__(self): return U("<" + str(self) + ">")
    def __str__(self): return U(str.__str__(self) + "!")
class B(bytes): pass
class W:
    def __bytes__(self): return B(b"abc")
    def __repr__(self): return U("w")
    def __format__(self, s): return U("f")
u = U("ab")
for x in (ascii(u), repr(u), str(u), str(W()), ascii(W()), format(W()), f"{W()}", f"{u!r}", f"{u}", "%s" % W(), bytes(W()), bytes(B(b"x")), "".join([u]), "x".join([u]), u.upper(), u + "", "" + u, u * 1, u[:], u.strip(), u.replace("z", ""), u.__str__(), object.__str__(u), format(u), "{}".format(u), str(object=u), u.zfill(1), u.ljust(1), u.translate({}), u.removeprefix("q"), u.expandtabs()): print(type(x).__name__, x.__class__ is str, str.__repr__(x) if isinstance(x, str) else x)
b = B(b"ab")
for x in (b + b"", b"" + b, b * 1, b[:], b.strip(), b.replace(b"z", b""), b"".join([b]), b.translate(None), b.ljust(1), bytes(b), b.__getnewargs__()[0]): print(type(x).__name__, x)
print("abc".__getnewargs__(), u.__getnewargs__(), type(u.__getnewargs__()[0]), (1.5).__getnewargs__(), (5).__getnewargs__(), (1j).__getnewargs__(), (1, 2).__getnewargs__())
for a, k in (((1, 1), {}), ((1, 1, 1), {}), ((1,), {"errors": 1}), ((1, ""), {"errors": 1}), ((b"x", "ascii", b"strict"), {}), ((b"x", "ascii"), {"errors": b"strict"}), ((b"x", "utf-8"), {"encoding": "ascii"}), ((b"x", "utf-8", "ignore"), {"encoding": "ascii"}), ((b"x", "utf-8", "strict"), {"errors": "ignore"}), (("x", "utf-8"), {}), ((), {"encoding": "ascii"}), ((), {"object": b"a", "encoding": "ascii"}), ((bytearray(b"a"), "ascii"), {}), ((memoryview(b"a"), "ascii"), {}), ((None, "a"), {})): t(str, *a, **k)
class Float(float, enum.Enum): PI = 3.1415926
class Int(enum.IntEnum): IDES = 15
class Str(enum.StrEnum): ABC = "abc"
print("%s, %s, %d, %i, %u, %f, %5.2f" % (Str.ABC, Str.ABC, Int.IDES, Int.IDES, Int.IDES, Float.PI, Float.PI), "%(foo)f" % {"foo": Float.PI}, "%s %r %x" % (Float.PI, Float.PI, Int.IDES)); t(lambda: f"{Float.PI:.2f} {Float.PI} {Int.IDES:x}")
t(b"\\N{foo}xx".decode, "unicode-escape", "ignore"); t(b"\\N{DIGIT ONE}x".decode, "unicode-escape"); t(b"\\N{foo}".decode, "unicode-escape"); t(b"a\\N{foo".decode, "unicode-escape"); t(b"\\Nx".decode, "unicode-escape"); t(b"\\N{LATIN SMALL LETTER A}\\N{}".decode, "unicode-escape", "replace")
for n in ("flags", "version_info", "hash_info", "float_info"):
    c = type(getattr(sys, n)); t(c, (1,) * 40); t(c, (1,)); t(c)
t(sys.exit, 1, 2); t(sys.exit); t(sys.exit, 5); t(sys.intern); t(sys.intern, b"a"); t(sys.intern, U("x")); t(sys.intern, 1)
q = sys.getswitchinterval()
for v in ("a", -1.0, 0.0, 0, 1e-05, 3, 0.05): t(sys.setswitchinterval, v); print(round(sys.getswitchinterval(), 6))
sys.setswitchinterval(q); t(sys.setswitchinterval)
r = sys.getrecursionlimit(); t(sys.setrecursionlimit); t(sys.setrecursionlimit, -42); t(sys.setrecursionlimit, 0); t(sys.setrecursionlimit, "a"); t(sys.setrecursionlimit, 1.5); sys.setrecursionlimit(10005); print(sys.getrecursionlimit()); sys.setrecursionlimit(r); t(sys.getrecursionlimit, 1)
def here(): return sys._getframemodulename(), sys._getframemodulename(1)
print(here()); print(str(sys._getframe()).startswith("<frame at 0x"), str(sys._getframe())[-24:]); t(sys._getframe, 1, 2); t(sys._getframe, 10 ** 9); t(sys._getframemodulename, 10 ** 6); t(lambda: sys._getframe(-1).f_lineno > 0)
i = sys.implementation; print(i.name.lower() == i.name, i.version[:2] == (i.version.major, i.version.minor), i.hexversion == sys.hexversion, hasattr(i, "cache_tag"))
