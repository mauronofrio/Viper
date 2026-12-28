import sys, math, types
import json as j
print(sys.modules["sys"] is sys, sys.modules["math"] is math, "json" in sys.modules, sys.modules["json"] is j, "nope" in sys.modules)
me = sys.modules[__name__]
setattr(me, "added", 5)
value = 3
print(me.value, me.__name__, me.added)
m = types.ModuleType("fake", "doc of fake"); m.x = 1
print(m.__name__, m.__doc__, m.x, isinstance(m, types.ModuleType))
class Lazy(types.ModuleType):
    def __init__(self, name): super().__init__(name); self.n = 0
    def __getattr__(self, k):
        if k.startswith("_"): raise AttributeError(k)
        self.n += 1; return k * 2
l = Lazy("lazy"); print(l.__name__, l.ab, l.n, isinstance(l, types.ModuleType), type(l).__name__)
sys.modules["fake"] = m; print(sys.modules["fake"].x)
