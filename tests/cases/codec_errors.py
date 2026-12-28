import codecs


def attempt(f, *a, **k):
    try:
        return f(*a, **k)
    except Exception as e:
        return type(e).__name__, str(e)


seen = []


def quote(e):
    seen.append((type(e).__name__, e.encoding, e.start, e.end, e.reason))
    if isinstance(e, UnicodeDecodeError):
        return "".join(f"%{b:02X}" for b in e.object[e.start:e.end]), e.end
    return "".join(f"&{ord(c):x};" for c in e.object[e.start:e.end]), e.end


codecs.register_error("my.quote", quote)
print(b"a\xff\xfeb\xe2\x82c".decode("utf-8", "my.quote"), b"x\x80y".decode("ascii", "my.quote"), b"\x81z".decode("cp1252", "my.quote"), b"\x00\xd8a\x00".decode("utf-16-le", "my.quote"))
print("aèéb€".encode("ascii", "my.quote"), "a€€".encode("latin-1", errors="my.quote"), "x\udc80y".encode("utf-8", "my.quote"), "a☃".encode("cp1252", "my.quote"))
print(seen)
codecs.register_error("skip", lambda e: ("?", e.start + 3)); print(b"ab\xffcdef".decode("utf-8", "skip"), "abècdef".encode("ascii", "skip"))
codecs.register_error("back", lambda e: ("!", -1)); print(b"ab\xffcdef".decode("ascii", "back"), "èabc".encode("ascii", "back"))
codecs.register_error("raw", lambda e: (b"\xff\x00", e.end)); print("aè".encode("ascii", "raw"), attempt(b"\xff".decode, "utf-8", "raw"))
for n, f in (("bad1", lambda e: 5), ("bad2", lambda e: ("x", 99)), ("bad3", lambda e: ("è", e.end)), ("bad4", lambda e: 1 // 0)):
    codecs.register_error(n, f); print(n, attempt("aè".encode, "ascii", n), attempt(b"a\xff".decode, "utf-8", n))
print(attempt("è".encode, "ascii", "nope"), attempt(codecs.lookup_error, "nope"), codecs.lookup_error("my.quote") is quote, attempt(codecs.register_error, "x", 3))
e = UnicodeEncodeError("ascii", "aèéb", 1, 3, "why"); d = UnicodeDecodeError("ascii", b"a\xff\xfeb", 1, 3, "why"); t = UnicodeTranslateError("aèéb", 1, 3, "why")
for n in ("strict", "ignore", "replace", "xmlcharrefreplace", "backslashreplace", "surrogateescape"):
    f = codecs.lookup_error(n); print(n, [attempt(f, x) for x in (e, d, t)])
print(codecs.ignore_errors(e), codecs.replace_errors(d), codecs.xmlcharrefreplace_errors(e), codecs.backslashreplace_errors(e), attempt(codecs.strict_errors, d))
codecs.register_error("strict2", codecs.strict_errors); print(attempt("è".encode, "ascii", "strict2"), attempt(codecs.ignore_errors, ValueError("x")))
