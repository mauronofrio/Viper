# sys._getframe, logging's line numbers, warnings and inspect.stack know who called
import functools, inspect, io, logging, os, sys, traceback, warnings


def where(n=1):
    f = sys._getframe(n)
    return f.f_code.co_name, f.f_lineno, os.path.basename(f.f_code.co_filename), f.f_globals["__name__"]


class A:
    def m(self): return where(), where(2)
    @property
    def p(self): return where()


def outer(): return A().m()
def gen():
    yield where()
    yield where(2)


print(outer())
print(A().p, list(gen()), (lambda: where())(), [where() for _ in range(1)], functools.partial(where, 1)()[0])
f = sys._getframe(); print(f.f_code.co_name, f.f_back, f.f_globals is globals(), f.f_globals["where"] is where)
try: sys._getframe(500)
except ValueError as e: print(e)


def names():
    f, out = inspect.currentframe(), []
    while f:
        out.append((f.f_code.co_name, f.f_lineno if out else 0)); f = f.f_back
    return out


def a(): return b()
def b():
    return names()


print(a())
print([(i.function, i.lineno, os.path.basename(i.filename)) for i in inspect.stack()], [x.name for x in traceback.extract_stack()])
out = io.StringIO(); h = logging.StreamHandler(out); h.setFormatter(logging.Formatter("%(filename)s:%(lineno)d %(funcName)s %(module)s %(message)s"))
log = logging.getLogger("x"); log.addHandler(h); log.setLevel(10); log.propagate = False


def work():
    log.info("one")
    log.log(20, "two", stacklevel=2)
    try: 1 / 0
    except ZeroDivisionError: log.error("three %s", 3)


work(); print(out.getvalue())


def old():
    warnings.warn("old is old", DeprecationWarning, stacklevel=2)


warnings.resetwarnings(); warnings.filterwarnings("default", category=DeprecationWarning, module="__main__")
for c in (DeprecationWarning, PendingDeprecationWarning, ImportWarning, ResourceWarning): warnings.simplefilter("ignore", c, append=True)
warnings.showwarning = lambda message, category, filename, lineno, file=None, line=None: print(os.path.basename(filename), lineno, category.__name__, message)
old()
for _ in range(3): old()
class Mine(PendingDeprecationWarning): pass
warnings.warn("hidden", Mine); warnings.warn("plain"); warnings.warn(UserWarning("inst"), stacklevel=9)
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    old(); warnings.warn("x", ResourceWarning)
    print([(x.category.__name__, str(x.message), x.lineno, os.path.basename(x.filename)) for x in w])
with warnings.catch_warnings():
    warnings.simplefilter("error")
    try: old()
    except DeprecationWarning as e: print("raised", e)
    warnings.filterwarnings("ignore", message="old"); old()
print(len(warnings.filters), warnings.formatwarning("m", UserWarning, "f.py", 3, ""), end="")


@warnings.deprecated("use new")
def dep(): return 1


print(dep())
class NT:
    def __init__(self): self.w = where()
print(NT().w, sorted([3, 1], key=lambda x: where()[1] * x), list(map(lambda x: where(2)[0], [1])))
