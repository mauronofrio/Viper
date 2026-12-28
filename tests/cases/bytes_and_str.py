def kind(name, f, *a):
    try: r = f(*a)
    except Exception as e: r = type(e).__name__
    print(name, "->", r)
for h, o in ((b"abcab", "a"), ("abcab", b"a"), (bytearray(b"abcab"), "a")):
    for m in "count find rfind index startswith endswith split rsplit partition rpartition strip lstrip join replace removeprefix removesuffix".split():
        a = (o, o) if m == "replace" else ([o, o],) if m == "join" else (o,)
        kind(m, lambda: getattr(h, m)(*a))
    kind("in", lambda: o in h); kind("add", lambda: h + o); kind("translate", lambda: h.translate(o)); kind("==", lambda: h == o); kind("tuple", lambda: h.startswith((o,)))
    kind("center", lambda: h.center(9, o)); kind("center2", lambda: h.center(9, h[:2])); kind("fromhex", lambda: h.fromhex("0a")); kind("maxsplit", lambda: h.split(None, 10**30))
kind("extend", bytearray().extend, "a"); kind("bytes list", bytes, ["a"]); kind("ba str", bytearray, "a"); kind("sub", lambda: type(type("B", (bytearray,), {}).fromhex("0a")).__name__)
