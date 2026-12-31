"""urllib.parse on many texts, odd ones too: the parts that Viper has in C++ give what the Python ones give."""
import hashlib
import random
import urllib.parse as u


class S(str):
    pass


def shown(f, *a, **k):
    try:
        r = f(*a, **k)
        return type(r).__name__, r
    except Exception as e:
        return type(e).__name__, str(e)


URLS = ["http://User:Pa%20ss@Host.Example:80/a/b;p?q=1&r#frag", "//host", "HTTP://[fe80::822a:a8ff:fe49:470c%tESt]:1234/keys", "http://[::1", "http://a]b", "http://[v1.x]/", "mailto:a@b", "a:b", "1a:b", "é:b", "http://é.com/ü?ß#ñ",
        "http://a\u2100b/", " \x00http://x/ ", "ht\ntp://x\t/y\r", "", "?", "#", "?#", "http:", "http://", "http:///p", "///p", "////p", "http://h?q", "http://h#f?x", "http://@h:", "http://a@b@c:1:2/", "x-y+z.1://h", "http://h:80a", "http://h:99999", "http://h:٣",
         "http://H%41:1", "http://host:0", "http://:80", "path;x=1", "http://a[b]c/", "http://u@[::1]:5x", "a" * 300 + ":x"]
for x in URLS:
    print(ascii(x)[:60], ascii(shown(u.urlsplit, x)))
    try:
        r = u.urlsplit(x)
    except ValueError:
        continue
    print("   ", *(ascii(shown(getattr, r, n)[1]) for n in ("hostname", "port", "username", "password", "_hostinfo")), ascii(r.geturl()), ascii(shown(u.urlparse, x)[1]))
    print("   ", ascii(shown(u.urlsplit, x, "ftp", False)[1]), ascii(shown(u.urljoin, "http://base/d/e?z", x)[1]), ascii(shown(u.urlsplit, x.encode())[1]))
print(shown(u.urlsplit, S("http://h/p")), shown(u.urlsplit, "//h", S("Http")), shown(u.urlsplit, "//h", " ht\ntp "), shown(u.urlsplit, "h", b"x"), shown(u.urlsplit, None), shown(u.urlsplit, 5), shown(u.urlsplit, bytearray(b"http://h")))

for parts in ("http", "h", "p", "q", "f"), ("", "h", "", "", ""), ("", "", "//p", "", ""), ("http", "", "", "", ""), ("http", "", "/p", "", ""), ("http", "", "p", "", ""), ("mine", "", "/p", "q", ""), ["", "", "p", "", "f"], ("http", "h", "", "q", ""), \
        (b"http", b"h", b"p", b"", b""), ("http", b"h", "p", "", ""), (S("http"), "h", "p", "", ""), ("a", "b"), "abcde", ("http", None, "/p", None, None), (None, "h", "p", "", ""), ("mine", "h", "/p", "", ""), (x for x in ("http", "h", "/p", "", "")), \
        u.SplitResult("http", "h", "p", "q", "f"), u.urlsplit("//h/p"), ("é", "ü", "ß", "ñ", "ç"):
    print(ascii(shown(u.urlunsplit, parts)))
u.uses_netloc.append("mine")
print(u.urlunsplit(("mine", "", "/p", "", "")))
u.uses_netloc.remove("mine")

TEXTS = ["", "abc", "a b/c~d-e_f.g", "é ü/ß", "%", "%%", "%4", "%41", "%zz", "%C3%A9", "%C3", "%c3%a9x%E2%82", "é%C3%A9é", "%ED%A0%80", "\ud800", "a+b", "%00", "\U0001f600", "%F0%9F%98%80", "%F4%90%80%80", "%C0%80", "a%2Fb%2fc", "é%C3é%A9", S("a b"), S("%41"), b"a b", b"%41\xff", bytearray(b"a b"), None, 5]
for x in TEXTS:
    print(ascii(x), *(ascii(shown(f, x)[1]) for f in (u.quote, u.quote_plus, u.unquote, u.unquote_plus, u.unquote_to_bytes, u.quote_from_bytes)))
    print("   ", *(ascii(shown(u.quote, x, *a)[1]) for a in ((""), (" "), ("é%"), (b"/ ",), (S("/"),), ("/", "latin-1"), ("/", None, "ignore"), ("/", "utf-8", "replace"), ("/", "utf-16"))), *(ascii(shown(u.unquote, x, *a)[1]) for a in (("latin-1",), ("utf-8", "strict"), ("utf-8", "ignore"), (None, None), ("utf-8", "nothing"), ("UTF-8",))))

r = random.Random(5)
sums = {}
for alphabet in "ab:/?#@[].1%", "ab:/?#@é%\n \x00;=&+", "hx1.:-+/", "%41c3A9éF":
    for _ in range(6000):
        x = "".join(r.choices(alphabet, k=r.randrange(14)))
        for f in u.urlsplit, u.urlparse, u.quote, u.quote_plus, u.unquote, u.unquote_plus, u.unquote_to_bytes, u.parse_qsl, lambda x: u.urlsplit(x).hostname, lambda x: u.urlsplit(x).port, lambda x: u.urlsplit(x).geturl(), lambda x: u.urlsplit(x, "s", False), lambda x: u.urljoin("http://a/b/c", x):
            k = getattr(f, "__name__", "?")
            sums.setdefault(k, hashlib.sha256()).update(ascii(shown(f, x)).encode())
for k, h in sums.items():
    print(k, h.hexdigest())
