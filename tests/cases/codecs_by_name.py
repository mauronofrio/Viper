import sys
names = "iso2022-jp shift-jis utf-7 cp1140 mac-roman koi8-r".split()
for n in names:
    try: print(n, len("abc".encode(n)))
    except Exception as e: print(n, type(e).__name__, e)
def f(n): return b"abc".decode(n)
for a, b in (("iso", "2022-jp"), ("big", "5"), ("cp", "1026"), ("hp-", "roman8")):
    try: print(f(a + b))
    except Exception as e: print(a, type(e).__name__, e)
