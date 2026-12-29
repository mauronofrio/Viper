# what methods written in C are: their type, name, repr, equality, pickle
import _bisect
import inspect
import math
import pickle
import sys
import time

for f in (str.upper, list.append, int.__add__, dict.fromkeys, bytes.fromhex, len, int.from_bytes, type(1.5).hex, time.sleep, math.sin):
    g = pickle.loads(pickle.dumps(f))
    print(g.__name__, g == f, g(*{"upper": ("a",), "__add__": (1, 2), "len": ("abc",)}.get(g.__name__, ())) if g.__name__ in ("upper", "__add__", "len") else "")
print(str.upper.__qualname__, str.upper.__objclass__, type(str.upper).__name__, hasattr(len, "__objclass__"), len.__self__, str.upper)
for f in (str.upper, int.__add__, len, "a".upper, object.__init__, list.__len__, dict.__contains__, bool.__add__, bool.__and__, object.__repr__, dict.fromkeys, str.maketrans,
          time.sleep, _bisect.bisect_left, math.sin, (1).__add__, [].__len__, "a".__contains__, {}.__contains__, [].append):
    print(repr(f).split(" at ")[0], type(f).__name__, f.__qualname__, f.__name__, inspect.isroutine(f), inspect.isbuiltin(f), inspect.ismethoddescriptor(f), inspect.isfunction(f), callable(f))
x = [3]
print(x.append == x.append, x.append == [3].append, dict.fromkeys == dict.fromkeys, len({x.append, x.append, len}))
print(sys.__stdout__ is sys.stdout, sys.__stdin__ is sys.stdin, sys.__stderr__ is sys.stderr)
