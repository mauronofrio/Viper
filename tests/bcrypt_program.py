"""What tests/test_packages.py runs with Python and with Viper for bcrypt."""
import bcrypt


def t(n, f, *a, **k):
    try: print(n, f(*a, **k))
    except BaseException as e: print(n, type(e).__name__, e, getattr(e, "__notes__", ""))


print({k: getattr(bcrypt, k) for k in bcrypt.__all__ if k[0] == "_"})
for n, p, s in ((1, b"Kk4DQuMMfZL9o", b"$2b$04$cVWp4XaNU8a4v1uMRum2SO"), (2, b"pass\0word", b"$2b$05$CCCCCCCCCCCCCCCCCCCCC."), (3, b"", b"$2a$04$CCCCCCCCCCCCCCCCCCCCC."), (4, b"\xff" * 72, b"$2y$04$abcdefghijklmnopqrstuu"), (5, b"x", b"$2x$04$abcdefghijklmnopqrstuu"), (6, b"\xff\xa3" * 9, b"$2b$04$/OK.fbVrR/bpIqNJ5ianF."),
    (7, b"a" * 73, b"$2b$04$cVWp4XaNU8a4v1uMRum2SO"), (8, "a", b"$2b$04$cVWp4XaNU8a4v1uMRum2SO"), (9, b"a", "b"), (10, b"a", b"nothing"), (11, b"a", b"$2b$04$cVWp4XaNU8a4v1uMRum2S"), (12, b"a", b"$2b$3$cVWp4XaNU8a4v1uMRum2SO"), (13, b"a", b"$2b$32$cVWp4XaNU8a4v1uMRum2SO"), (14, b"a", b"$2b$xx$cVWp4XaNU8a4v1uMRum2SO"), (15, b"a", b"$3b$04$cVWp4XaNU8a4v1uMRum2SO"), (16, b"a", b"$2b$04$cVWp4XaNU8a4v1uMRum2S!"), (17, b"a", b"$2b$04$cVWp4XaNU8a4v1uMRum2SZ"), (18, b"a", b"$2b$004$cVWp4XaNU8a4v1uMRum2SO"),
    (19, bytearray(b"a"), b"$2b$04$cVWp4XaNU8a4v1uMRum2SO"), (20, b"a", b"$2b$04$cVWp4XaNU8a4v1uMRum2SOextra"), (21, b"a", b"$2b$04cVWp4XaNU8a4v1uMRum2SO"), (22, b"a", b""), (23, b"a", b"$2b"), (24, b"a", b"$2b$"), (25, b"a", b"$2$04$cVWp4XaNU8a4v1uMRum2SO"), (26, b"a", b"\xff\xfe"), (27, b"a", b"$2b$\xff4$cVWp4XaNU8a4v1uMRum2SO"), (28, b"a", b"$2b$+4$cVWp4XaNU8a4v1uMRum2SO"), (29, b"a", b"$2b$04$cVWp4XaNU8a4v1uMRum2SO$")):
    t(n, bcrypt.hashpw, p, s)
h = bcrypt.hashpw(b"pw", b"$2b$06$cVWp4XaNU8a4v1uMRum2SO"); t("c", bcrypt.checkpw, b"pw", h); t("c", bcrypt.checkpw, b"pW", h); t("c", bcrypt.checkpw, b"pw", h[:-1]); t("c", bcrypt.checkpw, b"pw", b"x"); t("c", bcrypt.checkpw, "pw", h); t("c", bcrypt.checkpw, b"pw", "h"); t("c", bcrypt.checkpw, b"p" * 80, h)
g = bcrypt.gensalt(); print(len(g), g[:7], len(bcrypt.hashpw(b"q", bcrypt.gensalt(4, b"2a"))))
for a in ((3,), (32,), (4, b"2x"), (4, b"2y"), ("a",), (-1,), (4, "2b"), (70000,)): t(a, bcrypt.gensalt, *a)
t("k", lambda: bcrypt.kdf(b"password", b"salt", 32, 4, True).hex()); t("k", lambda: bcrypt.kdf(b"password", b"salt", 100, 60).hex()); t("k", lambda: bcrypt.kdf(password=b"p", salt=b"s", desired_key_bytes=1, rounds=50).hex())
for a in ((b"", b"s", 1, 1), (b"p", b"", 1, 1), (b"p", b"s", 0, 1), (b"p", b"s", 513, 1), (b"p", b"s", 1, 0), ("p", b"s", 1, 1), (b"p", "s", 1, 1), (b"p", b"s", -1, 1), (b"p", b"s", "x", 1), (b"p", b"s", 1, -1)): t(a, bcrypt.kdf, *a, True)
import warnings; warnings.simplefilter("error"); t("w", bcrypt.kdf, b"p", b"s", 8, 3)
t("m", bcrypt.hashpw, b"a"); t("m", bcrypt.kdf); t("m", bcrypt.checkpw, b"a", b"b", 3)
