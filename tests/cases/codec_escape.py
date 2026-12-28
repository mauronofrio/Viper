import codecs
def t(f):
    try: print(ascii(f()))
    except Exception as e: print(type(e).__name__, e)
S = "a\n\t\r\\'\"é€😀\x00\x7f\x80\u200b\ud800"
for enc in ("unicode_escape", "raw_unicode_escape", "unicode-escape", "Raw-Unicode-Escape"):
    t(lambda: S.encode(enc)); t(lambda: S.encode(enc).decode(enc) == S); t(lambda: codecs.lookup(enc).name)
for b in (rb"\n\x41\101\u00e9\U0001f600\q\\\'\"\a\b\f\v\7\0", rb"\x4", rb"\u12", rb"\U00110000", b"\\", b"abc\\\ndef", rb"\400", b"\xe9\\", rb"\N{x", rb"\ud83d\ude00", rb"\xzz ok"):
    for er in ("strict", "replace", "ignore"): t(lambda: b.decode("unicode_escape", er)); t(lambda: b.decode("raw_unicode_escape", er))
t(lambda: codecs.decode(r"caff\xe8", "unicode_escape")); t(lambda: codecs.encode("è\n", "unicode_escape")); t(lambda: codecs.escape_decode(b"\\x41\\n")[0]); t(lambda: bytes("\\t", "ascii").decode("unicode-escape"))
for b in (rb"\x41\101\n\q\\\'\"\t\a", b"\\", rb"\x4z", rb"\400", b"a\\\nb"): t(lambda: codecs.escape_decode(b))
t(lambda: codecs.escape_decode(rb"\x4z", "replace")); t(lambda: codecs.escape_encode(b"a'b\"\n\xff")); t(lambda: codecs.escape_encode(b"a'b")); t(lambda: str("x", "utf8")); t(lambda: str(5, "utf8")); t(lambda: str(b"x", "ascii"))
class St(set): pass
class Fs(frozenset): pass
print(St([1]), [St()], str(Fs([2])), f"{Fs()}")
