import codecs
def t(f, *a):
    try: print(ascii(f(*a)))
    except (UnicodeError, LookupError) as e: print(type(e).__name__, ascii(str(e)))
high = bytes(range(128, 256))
for e in ("cp1252", "windows-1251", "ISO-8859-15", "koi8_r", "cp437", "mac_roman", "cp037", "latin-1"):
    t(high.decode, e, "replace"); t(high.decode, e)
t("€uro".encode, "cp1252"); t("€uro".encode, "latin-1"); t("Привет".encode, "cp1251"); t("è€".encode, "ascii", "xmlcharrefreplace"); t("è€".encode, "ascii", "backslashreplace"); t("日è".encode, "cp1252", "replace")
t(b"\xe8".decode, "ascii"); t(b"a\xe8b".decode, "ascii", "replace"); t(b"a\xe8b".decode, "ascii", "ignore")
for b in (b"\xff", b"ab\xc3", b"\xc3(", b"\xe2\x82", b"\xe2\x82x", b"\xed\xa0\x80", b"\xf0\x9f\x98", b"\xc0\x80", b"\xf5abc", b"\xe0\x80\x80"):
    t(b.decode); t(b.decode, "utf-8", "replace"); t(b.decode, "utf-8", "backslashreplace"); t(b.decode, "utf-8", "surrogateescape")
t("\ud800x".encode); t("\udcff".encode, "utf-8", "surrogateescape"); t("a\ud800".encode, "utf-8", "replace"); t("\ud800".encode, "utf-8", "surrogatepass")
for e in ("utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-be", "utf-8-sig"): b = "aè😀".encode(e); print(b, b.decode(e) == "aè😀")
t(b"\xfe\xff\x00a".decode, "utf-16"); t(b"a".decode, "utf-16-le"); t(b"\x00\xd8".decode, "utf-16-le"); t(b"\xef\xbb\xbfx".decode, "utf-8-sig")
t(b"x".decode, "nope"); t("x".encode, "nope"); t(str, b"\xe8", "cp1252"); t(bytes, "è", "utf-16-le"); t(b"x\xff".decode, "ascii", "nohandler")
try: b"ab\xff".decode()
except UnicodeDecodeError as e: print(e.encoding, e.object, e.start, e.end, e.reason, len(e.args))
try: "aè".encode("ascii")
except UnicodeEncodeError as e: print(e.encoding, ascii(e.object), e.start, e.end, e.reason)
print(codecs.lookup("latin1").name, codecs.lookup("UTF8").name, codecs.lookup("cp1252").name, codecs.lookup("utf-8")[3].__name__)
d = codecs.getincrementaldecoder("utf-8")(errors="replace"); print(ascii([d.decode(b"a\xe2"), d.decode(b"\x82"), d.decode(b"\xac"), d.decode(b"\xc3", True)]))
d = codecs.getincrementaldecoder("cp1252")(); print(ascii(d.decode(b"\x80", True)))
for e in ("shift_jis", "euc_jp", "gb18030", "gbk", "big5", "euc_kr", "cp932", "cp949"):
    s = "日本" if e not in ("gbk", "gb18030") else "中文😀"[:3 if e == "gb18030" else 2]; b = s.encode(e); print(e, b, b.decode(e) == s); t(b"a\xff".decode, e); t(b[:-1].decode, e, "replace")
t("Bücher.example".encode, "idna"); t(b"xn--bcher-kva.example".decode, "idna"); t("ex.com".encode, "idna"); t("a..b".encode, "idna"); t(("a" * 64 + ".com").encode, "idna"); t("bücher".encode, "punycode")
with open("c.txt", "w", encoding="cp1252") as f: f.write("perché €\n")
print(open("c.txt", "rb").read().rstrip(), ascii(open("c.txt", encoding="cp1252").read()))
try: open("c.txt", encoding="utf-8").read()
except UnicodeDecodeError as e: print("strict", e.start)
