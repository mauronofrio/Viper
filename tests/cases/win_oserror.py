import sys
if sys.platform != "win32":
    print("only Windows"); raise SystemExit
for a in [(2, "x", None), (2, "x", None, None, None), (None, "x", None, 2), (5, "x", "f", 3, "g"), (None, "x", "f", 99999), (None, "x", None, -2147221005), (2, "x", None, None), (None, "x", None, 5), (1, "x", None, 183), (0, "x", None, 10061), (0, "x", None, 258), (0, "x", None, 109), (0, "x", None, 267), (0, "x", None, 10009), (7, "x", "f")]:
    e = OSError(*a)
    print(type(e).__name__, e.errno, e.args, str(e), e.winerror, e.filename, e.filename2)
e = PermissionError(None, "x", None, 2)
print(repr(e), e.errno)
print([OSError(None, "x", None, n).errno for n in range(300)], [OSError(None, "x", None, n).errno for n in range(9990, 10110)], OSError(0, "x", None, 1113).errno, OSError(0, "x", None, 1816).errno)


class Mine(OSError): pass


print(repr(Mine(0, "m", None, 3)), Mine(0, "m", None, 3).errno)
