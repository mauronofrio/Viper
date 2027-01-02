import builtins, importlib.machinery, importlib.util
ns = {}; getattr(builtins, "exec")("x = 1", ns); print(ns["x"], builtins.eval("1+1"), getattr(builtins, "ev" + "al")("2+2"))
print(importlib.machinery.ModuleSpec("a", None), importlib.util.find_spec("json").name)
def f(): return __spec__
print(f(), __spec__)
print(builtins.__debug__, "__debug__" in vars(builtins))
