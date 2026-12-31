import math
import sys

this = sys.modules[__name__]
names = []
for name in dir(math):
    if name in ("sin", "cos", "pi"):
        setattr(this, name, getattr(math, name))
        names.append(name)
globals()["hidden"] = 1
written = 2
__all__ = names + ["written"]
