# What used to end the program instead of raising an exception.
import abc
import copy
import operator
import os
import sys
from collections import OrderedDict, deque


def tell(f, *a):
    try:
        r = f(*a)
        print("ok", r if isinstance(r, (bool, int, type(None))) else type(r).__name__)
    except RecursionError:
        print("RecursionError")
    except Exception as e:
        print(type(e).__name__, "|", str(e)[:70] if not isinstance(e, (OSError, UnicodeError)) else "")


# names that cannot be file names
for name in ("\ud800", "a\udfffb", "x\0y", "a" * 40000, "", "\udc80"):
    print([f(name) for f in (os.path.exists, os.path.isfile, os.path.isdir, os.path.islink, os.path.lexists)])
if sys.platform == "win32":
    for name in ("\ud800", "\udc80"):
        for f in (os.stat, os.listdir, os.remove, os.rmdir, open, os.readlink):
            tell(f, name)
    d = "case_\ud83d_dir"
    os.mkdir(d)
    print(d in os.listdir("."), os.path.isdir(d), os.path.abspath(d).endswith(d))
    with open(os.path.join(d, "\udc80.txt"), "w") as f:
        f.write("x")
    print(ascii(os.listdir(d)))
    os.remove(os.path.join(d, "\udc80.txt"))
    os.rmdir(d)

# containers that hold themselves
x = []
x.append(x)
t = ([],)
t[0].append(t)
d = {}
d["foo"] = d
q = deque()
q.append(q)
o = OrderedDict()
o["a"] = o
for v in (x, t, d, q, o):
    y = copy.deepcopy(v)
    print(repr(v) == repr(y), repr(v)[:60])
    for op in (operator.eq, operator.ne):
        tell(op, y, v)
for op in (operator.lt, operator.le, operator.gt, operator.ge):
    tell(op, copy.deepcopy(x), x)
for make in (dict, OrderedDict):
    for view in ("keys", "values", "items"):
        e = make()
        if view == "keys":
            continue
        e[42] = getattr(e, view)()
        try:
            print(type(repr(e)))
        except RecursionError:
            print("RecursionError")
deep = []
for _ in range(100000):
    deep = [deep]
tell(repr, deep)
other = []
for _ in range(100000):
    other = [other]
tell(operator.eq, deep, other)


def gone(v):
    while v:
        v = v.pop()


gone(deep)
gone(other)


# exception classes whose __new__ gives something else
class E(Exception):
    def __new__(cls, *args, **kwargs):
        return cls


class F(Exception):
    def __new__(cls, *args): return 5


def g():
    yield


for c in (E, F):
    it = g()
    next(it)
    tell(it.throw, c)
    tell(it.throw, c, None, None) if False else None

    def r():
        raise c
    tell(r)

    def r2():
        raise ValueError from c
    tell(r2)
for bad in (5, None, "x", int, object()):
    it = g()
    next(it)
    tell(it.throw, bad)


class A(metaclass=abc.ABCMeta):
    pass


for bad in (4, None, "x"):
    tell(A.register, bad)
    tell(issubclass, bad, A)
