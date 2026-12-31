"""partition, encode, decode and the strings of JSON: the quick ways and all that must not take them."""
import json


class S(str):
    pass


class B(bytes):
    pass


def tried(f, *a, **k):
    try:
        r = f(*a, **k)
    except Exception as e:
        return type(e).__name__, str(e)
    if isinstance(r, tuple):                              # without the separator CPython gives the S or the B itself, Viper what is in it
        return tuple(str(x) if isinstance(x, str) else bytes(x) if isinstance(x, B) else x for x in r)
    return r, type(r).__name__


texts = ["", ":", "a", "a:b", "::", "a::b::c", "é:è", "abc", "日本:語", "x" * 20 + ":" + "y" * 20, "😀::😀", S("q:r"), S("plain"), S("")]
for t in texts:
    for sep in (":", "::", "é", "語", S(":"), "nothing", ""):
        print(tried(t.partition, sep), tried(t.rpartition, sep))
for t in (b"", b"a:b", b"::", B(b"k:v"), B(b"zz"), bytearray(b"m:n:o")):
    for sep in (b":", b"::", B(b":"), bytearray(b":"), b""):
        print(tried(t.partition, sep), tried(t.rpartition, sep))
for bad in (None, 1, b":", [":"]):
    print(tried("a:b".partition, bad), tried("a:b".rpartition, bad))
print(tried("a".partition), tried("a".partition, ":", ":"), tried(b"a".partition, ":"), tried("a:b".partition, sep=":"))
whole = "never there"
print(whole.partition(":")[0] is whole, whole.rpartition(":")[2] is whole)

names = ["utf-8", "UTF-8", "utf8", "U8", "latin1", "latin-1", "iso-8859-1", "ascii", "us-ascii", "cp1252", "utf-16", "utf_7", "nope", "", S("latin1")]
for t in ("", "plain text", "né", "€", "\ud800", "a.b", S("sub"), "x" * 40 + "\xff"):
    for e in names:
        print(repr(e), tried(t.encode, e), tried(t.encode, e, "replace"), tried(t.encode, encoding=e, errors="ignore"), tried(t.encode, e, errors="nothing"))
    print(tried(t.encode), tried(t.encode, errors="replace"), tried(t.encode, errors=None), tried(t.encode, None), tried(t.encode, "utf-8", "strict", 1), tried(t.encode, coding="x"), tried(t.encode, 1), tried(t.encode, "utf-8", errors=2))
for b in (b"", b"plain text", b"n\xc3\xa9", b"\xff\xfe", b"\x80", bytearray(b"changes"), B(b"sub"), b"x" * 40 + b"\xe9"):
    for e in names:
        print(repr(e), tried(b.decode, e), tried(b.decode, e, "replace"), tried(b.decode, encoding=e, errors="ignore"), tried(b.decode, e, errors="nothing"))
    print(tried(b.decode), tried(b.decode, errors="replace"), tried(b.decode, errors=None), tried(b.decode, "utf-8", "strict", 1), tried(b.decode, coding="x"), tried(b.decode, 1))
print(type(S("a").encode("latin1")).__name__, type(B(b"a").decode("latin1")).__name__, "a\0b".encode("latin1"), tried("a".encode, "utf\0-8"))

for n in range(0, 20):                                    # every place of the eight bytes looked at together
    for c in ('"', "\\", "\n", "\x00", "\x1f", "\x20", "\x7f", "~", "é", "€", "😀", "\ud800", "!", "#", "[", "]"):
        t = "k" * n + c + "k" * (19 - n)
        a, b = json.dumps(t), json.dumps({t: [t, t + t]}, ensure_ascii=False)
        assert json.loads(a) == t and json.loads(b) == {t: [t, t + t]}
        print(ascii(a), ascii(b))
print(json.dumps([S("sub"), {S("k"): "v"}, "", "a" * 100]), json.dumps("".join(map(chr, range(256)))))
