import sys
def chain(e):
    out, tb = [], e.__traceback__
    while tb is not None:
        out.append((tb.tb_frame.f_code.co_name, tb.tb_lineno)); tb = tb.tb_next
    return out
def a(n):
    if n: return a(n - 1)
    raise ValueError("deep")
def b():
    x = 1
    return a(2)
try: b()
except ValueError as e: print(chain(e)); keep = e
def rethrow():
    try: b()
    except ValueError: raise
def wrap():
    try: b()
    except ValueError as e: raise KeyError("w") from e
def fin():
    try: b()
    finally: x = 2
for f in (rethrow, wrap, fin):
    try: f()
    except Exception as e: print(f.__name__, chain(e), chain(e.__cause__) if e.__cause__ else None)
class C:
    def __init__(self): self.go()
    def go(self): return {}["k"]
try: C()
except KeyError as e: print(chain(e))
def gen():
    yield 1
    raise RuntimeError("g")
def use(): return [x for x in gen()]
try: use()
except RuntimeError as e: print(chain(e)[-1])
try: (lambda: 1 / 0)()
except ZeroDivisionError as e: print(chain(e), sys.exc_info()[2].tb_lineno)
print(ValueError(1).__traceback__, chain(keep.with_traceback(None)))
try: raise keep
except ValueError as e: print(chain(e))
def swallow():
    try: a(0)
    except ValueError: pass
    raise OSError("after")
try: swallow()
except OSError as e: print(chain(e), chain(e.__context__) if e.__context__ else None)
