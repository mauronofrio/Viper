# When an exception is let go; warnings of strptime; gc.get_referents.
import weakref, warnings, time, gc, datetime
class MyException(Exception):
    def __init__(self, obj): self.obj = obj
class MyObj: pass
def run(f):
    obj = MyObj(); wr = weakref.ref(obj); f(obj); del obj; print(f.__name__, wr())
def raising(o): raise MyException(o)
def a(o):
    try: raising(o)
    except MyException:
        try:
            try: raise
            finally: raise
        except MyException: pass
def b(o):
    try: raising(o)
    except MyException:
        try: raise
        except MyException: pass
def c(o):
    try: raising(o)
    except MyException:
        try:
            try: 1 / 0
            finally: raise
        except Exception as e: print(type(e).__name__)
def d(o):
    try: raising(o)
    except MyException:
        try:
            try: raise
            finally: raise KeyError
        except KeyError as e: print(type(e).__name__, type(e.__context__).__name__, type(e.__context__.__context__).__name__)
def e(o):
    try: raising(o)
    except MyException as x:
        try: raise x
        except MyException: pass
def g(o):
    try:
        try: raising(o)
        except MyException as x: raise x
    except MyException as x: print(x.__context__)
for f in (a, b, c, d, e, g): run(f)
def h():
    try: raise ValueError(1)
    except ValueError as v:
        try: raise KeyError(2) from v
        except KeyError as k:
            try: raise v
            except ValueError as z: print(z is v, repr(z.__context__), repr(z.__cause__), repr(k.__context__), repr(k.__cause__))
h()
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); print(time.strptime('02-07 18:28', '%m-%d %H:%M')[:5], [(str(x.message)[:60], x.filename == __file__, x.lineno) for x in w])
print(sorted(gc.get_referents([1, 2], {3: 4}, (0, 0, 0))), gc.get_referents(1, "a", 4j))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); print(datetime.datetime.strptime("03", "%d"), datetime.datetime.strptime("03 24", "%d %y"), datetime.datetime.strptime("03", "%m"), [(x.filename == __file__, x.lineno) for x in w])
def in_except():
    try: 1/0
    except: in_except()
def after():
    try: 1/0
    except: pass
    after()
for f in in_except, after:
    try: f()
    except RecursionError as e: print(f.__name__, e)
