# try: ... getattr(...) / except AttributeError: the usual way to ask for an attribute, without an exception being made.
import html, sys
class P:
    x = 1
    @property
    def bad(self): return self.nothing
    @property
    def worse(self): raise ValueError("v")
class G:
    def __getattr__(self, n):
        if n == "no": raise AttributeError("G " + n)
        return "g " + n
class O:
    def __getattribute__(self, n):
        if n == "no": raise AttributeError("O " + n)
        return object.__getattribute__(self, n)
def first(o, n):
    try:
        return getattr(o, n)
    except AttributeError:
        pass
    try:
        return o[n]
    except (TypeError, LookupError, AttributeError):
        return "undefined"
def show(f, *a):
    try: print(repr(f(*a)).split(" at 0x")[0])
    except Exception as e: print(type(e).__name__, e, repr(e.__context__))
for o in (P(), G(), O(), {"x": 5, "no": 6}, [1], "s", 5, None, P, sys, len, first):
    for n in ("x", "no", "bad", "worse", "upper", "__name__", "é"): show(first, o, n)
show(first, P(), 5); show(first, P(), None)
def handled(o):
    try: v = getattr(o, "zz")
    except AttributeError: v = "none", sys.exc_info()[0] is None
    return v
def plain(o):
    try: v = getattr(o, "zz")
    except AttributeError: v = None
    return v
def bare(o):
    try: getattr(o, "zz")
    except AttributeError: raise
def named(o):
    try: return getattr(o, "zz")
    except AttributeError as e: return str(e), e.name, e.obj is o
def other(o):
    try: return getattr(o, "zz")
    except KeyError: return "key"
    except AttributeError: return "attribute"
def tuples(o):
    try: return getattr(o, "zz")
    except (TypeError, AttributeError): return "either"
def orelse(o):
    try: v = getattr(o, "zz")
    except AttributeError: return "no"
    else: return "else", v
def final(o):
    out = []
    try:
        try: out.append("start"); v = getattr(o, "zz")
        except AttributeError: pass
        try: return getattr(o, "zz"), out
        except AttributeError: pass
        finally: out.append("fin")
        return out
    finally: out.append("last")
def loop(items):
    out = []
    for i in items:
        try: out.append(getattr(i, "zz")); getattr(i, "yy")
        except AttributeError: continue
        out.append("both")
    for i in items:
        try: q = getattr(i, "zz")
        except AttributeError: break
        out.append(q)
    return out
def unbound(o):
    try: v = getattr(o, "zz")
    except AttributeError: pass
    return v
def inner(o):
    try: raise KeyError(1)
    except KeyError:
        try: getattr(o, "zz")
        except AttributeError: pass
        return repr(sys.exc_info()[1])
def gen(o):
    try: yield getattr(o, "zz")
    except AttributeError: pass
    yield "end"
def replaced(o):
    try: return getattr(o, "zz")
    except AttributeError: 1 / 0
a, b = P(), P(); b.zz = "Z"
for f in (handled, plain, bare, named, other, tuples, orelse, final, unbound, inner, replaced): show(f, a); show(f, b)
show(loop, [a, b, a]); show(loop, [b, b]); show(lambda: list(gen(a))); show(lambda: list(gen(b)))
def shadow(getattr):
    try: return getattr(1, 2)
    except AttributeError: return "x"
show(shadow, lambda a, b: a + b)
def renamed(o, AttributeError=KeyError):
    try: return getattr(o, "zz")
    except AttributeError: return "never"
show(renamed, a); show(renamed, a, AttributeError)
# escaping
class S(str): pass
for s in ("", "plain", "<a href=\"x\">'&amp;'</a>", "è<\U0001f600>\0&", S("<s>"), S("s")): show(html.escape, s); show(html.escape, s, False); print(type(html.escape(s)).__name__, html.unescape(html.escape(s)) == s)
show(html.escape, 5); show(html.escape, b"<")
