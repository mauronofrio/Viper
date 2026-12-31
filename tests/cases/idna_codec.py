"""The codec idna needs punycode, which only its own module names."""
for name in "xn--e1aybc.example", "пример.рф", "bücher.example", "plain.example":
    data = name.encode("idna")
    print(name, data, data.decode("idna"), name.encode("ascii", "replace"))
try:
    ("a" * 64).encode("idna")
except UnicodeError as e:
    print(type(e).__name__)
