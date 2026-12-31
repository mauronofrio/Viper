"""dir() and vars() of classes agree; types.__all__."""
import types


class Plain: pass


class Other:
    x = 1
    def f(self): return self.x


known = set(dir(Plain))
print(sorted(k for k in vars(Other) if k not in known), sorted(vars(Plain)))
print(sorted(set(vars(Other)) - set(dir(Other))), "__firstlineno__" in dir(Other), "__static_attributes__" in dir(Other), type(Other.__firstlineno__).__name__)
print(len(types.__all__) > 40, "FunctionType" in types.__all__, [n for n in types.__all__ if not hasattr(types, n)], [n for n in types.__all__ if n[0] == "_"], sorted(types.__all__))
