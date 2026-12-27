class AppErr(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
class Sub(AppErr): pass
def f(k):
    try:
        if k == 0: return "ret"
        if k == 1: raise Sub("bad", 7)
        if k == 2: [][1]
        if k == 3: {}["x"]
        if k == 4: int("zz")
        if k == 5: None.foo
        if k == 6: 1 + "a"
        if k == 7: "a" + 1
        if k == 8: undefined_name
        if k == 9: raise SystemError if False else RuntimeError
        if k == 10: assert k == 0, "msg"
        if k == 11: len(5)
        if k == 12: (1)()
        if k == 13: float("x")
        if k == 14: "abc".index("z")
        if k == 15: [1].remove(2)
        if k == 16: 1 < "a"
        if k == 17: {[]: 1}
        if k == 18: 5[0]
        if k == 19: for_ = [x for x in 5]
    except AppErr as e: return (type(e).__name__, str(e), e.code, e.args)
    except (IndexError, KeyError) as e: return repr(e), str(e)
    except Exception as e: return type(e).__name__, str(e)
    else: return "else"
    finally: print("fin", k, end="; ")
for i in range(21): print(f(i))
def g():
    for i in range(3):
        try:
            if i == 1: continue
            if i == 2: break
            print("body", i)
        finally: print("f", i)
    else: print("no")
    try: return 1
    finally: return 2
print(g())
try:
    try: raise ValueError("a")
    except ValueError as e: raise KeyError("b") from e
except KeyError as e: print(repr(e.__cause__), repr(e.__context__))
try:
    try: 1 / 0
    finally: print("cleanup")
except ZeroDivisionError as e: print(e)
def rer():
    try: raise ValueError("again")
    except ValueError: raise
try: rer()
except ValueError as e: print(e)
def rec(n): return rec(n + 1)
try: rec(0)
except RecursionError as e: print(e)
try: raise ValueError
except ValueError as e: print(repr(e), e.args)
print(ValueError("x") == ValueError("x"), repr(OSError(2, "no")), str(OSError(2, "no")))
try: open("/definitely/not/here.txt")
except FileNotFoundError as e: print(e, e.errno)
def nested():
    try:
        try: raise TypeError("t")
        except ValueError: print("wrong")
        finally: print("inner")
    except TypeError as e: print("outer", e)
nested()
for i in []: pass
else: print("empty else")
while True:
    try: break
    finally: print("brk")
import sys
try: sys.exit(3)
except SystemExit as e: print("exit", e.code)
