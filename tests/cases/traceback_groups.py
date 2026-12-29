# traceback: groups, chains, notes, syntax errors, suggestions, limits.
import traceback, sys, warnings, io, os

def show(e, **k):
    for l in "".join(traceback.format_exception(e, **k)).replace(__file__, "f").replace(os.path.basename(__file__), "f").split("\n"):
        if "File" in l or not l.lstrip(" |").startswith(("return", "raise", "try", "~", "^", "chain", "def ", "rec", "except")): print(l)
def only(e, **k): print("".join(traceback.format_exception_only(e, **k)), end="")

only(ExceptionGroup("A\n1", [ValueError("B"), ExceptionGroup("C", [KeyError(3)])]), show_group=True)
e = SyntaxError("bad", ("x.py", 23, 3, "  a b c\n", 23, 5)); only(e)
only(SyntaxError("bad", ("x.py", None, None, None))); only(SyntaxError("bad", (None, 100, None, None))); only(SyntaxError())
only(SyntaxError("msg", ("file.py", 1, 5, "text", 1, 0))); only(SyntaxError("msg", ("file.py", 1, -3, "text", 1, 9)))
only(IndentationError("ind", ("a", 1, 1, "\tz", 2, 1)))
e = ValueError("x"); e.add_note("n1\nn2"); e.add_note(""); only(e); e.__notes__ = 5; only(e); e.__notes__ = [1, "a"]; only(e); e.__notes__ = "abc"; only(e)

class Bad(Exception):
    def __str__(self): raise ZeroDivisionError
class BadNote:
    def __str__(self): raise TypeError
    def __repr__(self): raise TypeError
only(Bad()); e.__notes__ = BadNote(); only(e); e.__notes__ = [BadNote()]; only(e)
Bad.__module__ = "m"; only(Bad()); Bad.__module__ = 5; only(Bad()); Bad.__qualname__ = "Q.W"; only(Bad())
only(None); print(traceback.format_exception(None)); print(traceback.format_exc())
for f, a in ((traceback.format_exception, (5,)), (traceback.format_exception, (ValueError(), None)), (traceback.print_last, ())):
    try: f(*a)
    except (TypeError, ValueError) as x: print(type(x).__name__, x)

def rec(n): return rec(n - 1) if n else 1 / 0
try: rec(8)
except ZeroDivisionError as x:
    show(x); show(x, limit=2); show(x, limit=-2); show(x, limit=0)
    print([(f.lineno, f.name) for f in traceback.extract_tb(x.__traceback__, 3)])
    sys.tracebacklimit = 1; show(x); del sys.tracebacklimit
    traceback.clear_frames(x.__traceback__)

def chain():
    try:
        try: 1 / 0
        except ZeroDivisionError as a: raise KeyError("k") from a
    except KeyError:
        try: raise ValueError("v")
        except ValueError: raise ExceptionGroup("g", [OSError("o"), ExceptionGroup("h", [TypeError(i) for i in range(17)])])
try: chain()
except ExceptionGroup as x:
    show(x); t = traceback.TracebackException.from_exception(x, max_group_width=2, max_group_depth=1); print("".join(l for l in t.format(chain=False) if "File" not in l).count("\n"))
    print(t == traceback.TracebackException.from_exception(x, max_group_width=2, max_group_depth=1), t == traceback.TracebackException(ValueError, ValueError(), None), t == 5, str(t), t.exc_type_str, t.__cause__, len(t.exceptions))
a, b = ValueError(1), ValueError(2); a.__cause__ = b; b.__cause__ = a; show(a)

class Blue:
    blech = _priv = None
class NoArgs:
    blech = None
    def __getattr__(self, name): raise AttributeError()
class Args:
    blech = None
    def __getattr__(self, name): raise AttributeError("own", name)
for o, n in ((Blue(), "bluch"), (Blue(), "_priw"), (Blue(), "priv"), (NoArgs(), "bluch"), (Args(), "bluch"), ([], "apend"), (sys, "exut"), (Blue, "blech_"), (5, "reel")):
    try: getattr(o, n)
    except AttributeError as x: only(x); print(x.name, x.obj is o, x.args)
try: NoArgs().bluch
except AttributeError as x: only(x); print(x.name)
try: chian()
except NameError as x: only(x); print(x.name)
try: Zerodivisionerror
except NameError as x: only(x)
try: subprocess
except NameError as x: only(x)
try: from sys import exut
except ImportError as x: only(x); print(x.name_from)

s = traceback.StackSummary.from_list([("a.py", 1, "f", "x = 1"), ("a.py", 1, "f", " x = 1\n y")] * 3 + [traceback.FrameSummary("b.py", 2, "g", line="  q  ", locals={"z": 1, "a": "s"})])
print("".join(s.format()), s[0], list(s[0]), s[0][-1], len(s[0]), s[0] == ("a.py", 1, "f", "x = 1"), s[-1].locals, s[0].end_lineno, s[0].colno)
class Skip(traceback.StackSummary):
    def format_frame_summary(self, f, **k): return None if f.name == "g" else f.name + "\n"
print(Skip(s).format()); traceback.print_list(s[:1], file=sys.stdout)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); t = traceback.TracebackException(ValueError, ValueError(1), None); print(t.exc_type, [str(i.message) for i in w])
    print(traceback.TracebackException(ValueError, ValueError(1), None, save_exc_type=False).exc_type)
o = io.StringIO(); traceback.print_exception(ValueError("z"), file=o); print(o.getvalue(), sorted(traceback.__all__) == sorted(set(traceback.__all__)))
print("".join(traceback.format_exception(ValueError("z"), colorize=True)).encode())
