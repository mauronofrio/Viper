# codecs: every function that CPython writes in C, the stateful classes, transforms, registered codecs and error handlers.
import codecs
import io


def tell(f, *a, **k):
    try:
        print(f(*a, **k))
    except Exception as e:
        print(type(e).__name__, e, getattr(e, "__notes__", ""))


text = "aé€\U0001f600+~-\n"
for name in ("utf_8", "utf_16", "utf_16_le", "utf_16_be", "utf_32", "utf_32_le", "utf_32_be", "utf_7", "unicode_escape", "raw_unicode_escape"):
    b, n = getattr(codecs, name + "_encode")(text)
    d = getattr(codecs, name + "_decode")
    print(name, b, n, d(b, "strict", True))
    for k in range(1, len(b)):
        print(d(b[:k], "strict", False), end=" ")
    print()
    tell(d, b[:-3] if name != "utf_8" else b"ab\xe2\x82", "strict", True)
    tell(getattr(codecs, name + "_encode"), 5)
    tell(d, 5)
print(codecs.utf_16_ex_decode(b"\xfe\xff\0a", "strict", 0, True), codecs.utf_16_ex_decode(b"a\0", "strict", 0, True), codecs.utf_32_ex_decode(b"a\0\0\0", "strict", -1))
print(codecs.latin_1_encode("é"), codecs.ascii_decode(b"abc"), codecs.readbuffer_encode("é"), codecs.readbuffer_encode(b"x"))
table = codecs.charmap_build("abc\ufffe" + "".join(map(chr, range(4, 256))))
print(codecs.charmap_encode("cab", "strict", table), codecs.charmap_decode(b"\0\1\2", "strict", "abc"), codecs.charmap_decode(b"\0\5", "replace", "abc"), codecs.charmap_decode(b"\0\5", "backslashreplace", {0: 97}))
tell(codecs.charmap_encode, "xyz\u1234", "strict", table)
tell(codecs.charmap_decode, b"\0\7", "strict", "abc")
print(codecs.charmap_encode("a\u1234b", "xmlcharrefreplace", {i: i for i in range(128)}))
for b in (b"+", b"+A", b"+AG", b"+AGE", b"+AGEA", b"+!", b"\xff", b"a+2AE-", b"+AGE-b", b"+-", b"+AGE!"):
    for e in ("strict", "replace"):
        tell(codecs.utf_7_decode, b, e, True)

for name in ("utf-8", "utf-16", "utf-32", "utf-8-sig", "utf-7", "cp1252", "latin-1"):
    s = "héllo\nwörld\r\nx\u2028y" if name not in ("cp1252", "latin-1") else "héllo\nwörld\r\nx"
    info = codecs.lookup(name)
    print(repr(info)[:45], info.name, len(info), info._is_text_encoding)
    raw = s.encode(name)
    dec = info.incrementaldecoder()
    print("".join(dec.decode(raw[i:i + 1]) for i in range(len(raw))) + dec.decode(b"", True) == s, dec.getstate())
    enc = info.incrementalencoder()
    print(b"".join(enc.encode(c) for c in s) == raw, enc.getstate())
    r = codecs.getreader(name)(io.BytesIO(raw))
    print([r.readline() for _ in range(5)], r.read())
    r.seek(0)
    print(r.read(3), r.readlines())
    w = codecs.getwriter(name)(io.BytesIO())
    w.write("é")
    w.writelines(["a", "b"])
    print(w.getvalue())
    rw = codecs.StreamReaderWriter(io.BytesIO(raw), info.streamreader, info.streamwriter)
    print(next(rw), rw.read(2))
f = codecs.EncodedFile(io.BytesIO("é\n".encode("latin-1")), "utf-8", "latin-1")
print(f.read())

for name, data in (("base64", b"hello world"), ("hex", b"\x01\xff"), ("zlib", b"aaaa"), ("bz2", b"aaaa"), ("quopri", b"a=\xe9"), ("uu", b"cat"), ("rot13", "Hello")):
    e = codecs.encode(data, name)
    print(name, e if name not in ("zlib", "bz2") else type(e), codecs.decode(e, name), codecs.lookup(name).name)
tell("abc".encode, "rot13")
tell(b"abc".decode, "hex")
tell(codecs.decode, b"zz", "hex")
tell(codecs.lookup, "no such")
tell("a".encode, "no such")
tell(codecs.lookup, 5)
tell(b"\xff".decode, "undefined")


def find(name):
    print("asked for", name)
    if name == "upper_case":
        return codecs.CodecInfo(lambda s, e="strict": (s.upper().encode(), len(s)), lambda b, e="strict": (bytes(b).decode().lower(), len(b)), name="upper-case")
    if name == "wrong":
        return codecs.CodecInfo(lambda s, e="strict": (s, 1), lambda b, e="strict": b)
    if name == "bad":
        return 5


codecs.register(find)
print("abc".encode("Upper-Case"), b"ABC".decode("upper case"), codecs.encode("x", "upper_case"))
for n in ("wrong", "bad"):
    tell("a".encode, n)
    tell(b"a".decode, n)
codecs.unregister(find)
tell("a".encode, "upper-case")
tell(codecs.register, 5)

print(codecs.BOM32_LE, codecs.BOM64_BE, codecs.make_identity_dict(range(3)), codecs.make_encoding_map({1: 2, 3: 2}))
for h in ("strict", "surrogatepass", "surrogateescape"):
    tell(codecs.lookup_error(h), UnicodeEncodeError("utf-8", "\ud800", 0, 1, "x"))
    tell(codecs.lookup_error(h), UnicodeDecodeError("utf-8", b"\xed\xa0\x80", 0, 1, "x"))
print(list(codecs.iterdecode([b"\xe2", b"\x82\xac"], "utf-8")), list(codecs.iterencode(["a", "b"], "utf-16")))
print(codecs.escape_encode(b"a\n'"), codecs.escape_decode(rb"a\n\x41"))
