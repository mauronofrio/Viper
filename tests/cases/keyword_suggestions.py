# Misspelt keywords: never ignored, and the right name is suggested.
import re, json, pickle
def f(alpha, *, beta=1): pass
def t(g, *a, **k):
    try: g(*a, **k)
    except TypeError as e: print(e)
t(f, alpah=1); t(f, 1, bta=2); t(f, 1, zzz=2); t(property, fgett=1); t(sorted, [], revers=1); t(open, "x", mod="r"); t(int, "1", bas=2); t(str, encodin=1); t(print, ends=1); t(json.dumps, 1, indnt=2); t(re.compile, "a", flag=1); t([].sort, kye=1)
t("a".split, seps=1); t("a".encode, encodings="a"); t(sum, [1], strt=1); t(round, 1.5, ndigit=1); t(max, 1, 2, defalt=1); t(zip, stric=1); t(pickle.dumps, 1, protocl=1); t(complex, rea=1); t(bytes, b"", encodng=1); t(compile, "1", "x", "eval", flag=1); t(bytearray, sorce=1)
t(f, 1, alph=1, bet=2); t(lambda first, second: 0, firs=1, secon=1)
class C:
    def __init__(self, value): pass
t(C, valeu=1); t(re.sub, "a", "b", "c", cont=1); t((5).to_bytes, lenght=1); t(memoryview(b"").cast, "B", shap=1); t("".expandtabs, tabsiz=1); t(divmod, x=1)


def named(f):
    try: print(f())
    except Exception as e: print(type(e).__name__, e)


view = memoryview(b"ab"); bound = view.tobytes
for f in (lambda: view.tobytes(order=None), lambda: bound(order="C"), lambda: memoryview.tobytes(view, order="C"), lambda: view.cast(format="B").nbytes,
          lambda: view.hex(sep=":"), lambda: view.tolist(x=1), lambda: view.release(x=1)): named(f)
