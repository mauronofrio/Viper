def t(f):
    try: f()
    except ImportError as e: print(type(e).__name__, e, e.name)
def a():
    try: import notthere_a.sub
    except ModuleNotFoundError as e: print(e, e.name)
def b():
    try: from notthere_b.sub.more import x
    except ModuleNotFoundError as e: print(e, e.name)
def c():
    try: import email.nothere.more
    except ImportError as e: print(e, e.name)
def d(): __import__("notthere_c.sub")
def e():
    import importlib; importlib.import_module("notthere_d.sub")
def f():
    try: from email.nothere import x
    except ImportError as e: print(e, e.name)
for x in (a, b, c, d, e, f): t(x)
import math, json, importlib
for n in ("math.x", "json.decoder.y", "json.nope.z", "os.nope"):
    t(lambda: __import__(n))
    if n[0] != ".": t(lambda: importlib.import_module(n))
