# The source lines are not part of a compiled program: only what does not depend on them is compared.
import traceback, sys, io, re
def strip(s): return re.sub(r'File ".*?"', "File", "\n".join(l for l in s.split("\n") if not l.startswith("    ")))
def f(n):
    if n: f(n - 1)
    else: raise ValueError("x")
def g():
    try: f(1)
    except ValueError as e: raise KeyError("k") from e
def h():
    try: f(0)
    except ValueError: raise TypeError("t")
for fn in (g, h, lambda: f(6)):
    try: fn()
    except Exception as e:
        print(strip(traceback.format_exc())); print(strip("".join(traceback.format_exception(e, chain=False)))); k = e
        print([(x.name, x.lineno) for x in traceback.extract_tb(e.__traceback__)][:3], len(traceback.format_tb(e.__traceback__)))
        o = io.StringIO(); traceback.print_exc(file=o); print(strip(o.getvalue()) == strip(traceback.format_exc()))
        o = io.StringIO(); traceback.print_exception(type(e), e, e.__traceback__, limit=1, file=o); print(strip(o.getvalue()))
try: raise OSError(2, "no")
except OSError as e: e.add_note("a note"); print(traceback.format_exception_only(e), traceback.format_exception_only(type(e), e))
print([ln for _, ln in traceback.walk_tb(k.__traceback__)])
te = traceback.TracebackException.from_exception(k); print(te.exc_type.__name__, str(te), len(te.stack), strip("".join(te.format())) == strip("".join(traceback.format_exception(k))))
def g2():
    try: raise ValueError("hidden")
    except ValueError: raise KeyError("shown") from None
try: g2()
except KeyError: print(strip(traceback.format_exc()))
