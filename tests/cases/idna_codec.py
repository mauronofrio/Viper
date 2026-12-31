"""The codec idna needs punycode, which only its own module names."""
for name in "xn--e1aybc.example", "пример.рф", "bücher.example", "plain.example":
    data = name.encode("idna")
    print(name, data, data.decode("idna"), name.encode("ascii", "replace"))
try:
    ("a" * 64).encode("idna")
except UnicodeError as e:
    print(type(e).__name__)

# names that need no change: Viper answers without the codec, after the first
for name in "localhost", "a", "a.b", "a.b.", ".", ".a", "a..b", "", "A.Com", "x" * 63, "x" * 64, "x" * 63 + ".y", "y." + "x" * 64, "xn--n3h.net", "sp ace_!", "a\x00b", "localhost", "é.it":
    for errors in "strict", "ignore", "replace":
        try:
            print(repr(name[:12]), errors, name.encode("idna", errors))
        except UnicodeError as e:
            print(type(e).__name__, e)
