from __future__ import annotations
import sys
from itertools import islice
ns = {}; exec("def f(a: Nope, b: int = 1) -> Other: return a\nx: Missing = 3\nclass C:\n    y: Gone", dict(globals()), ns)
print(ns["f"].__annotations__, ns["C"].__annotations__, ns["f"](4), ns["x"])
def g():
    n = {}; exec("def h(q: Never): pass", n); return n["h"].__annotations__
print(g())
try: 1 / 0
except ZeroDivisionError as e:
    t = e.__traceback__; f = t.tb_frame
    p = next(islice(f.f_code.co_positions(), f.f_lasti // 2, None)); print(len(p), type(p[0]).__name__, type(next(iter(f.f_code.co_lines()))[2]).__name__)
