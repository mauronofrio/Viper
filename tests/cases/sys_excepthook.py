import sys, atexit
def hook(t, v, tb): print("hooked", t.__name__, v)
print(sys.excepthook is sys.__excepthook__); sys.excepthook = hook
def f(*a, **k): print("exit", a, k)
atexit.register(f, 1, k=2); atexit.register(print, "gone"); atexit.register(f, 3); atexit.unregister(print)
raise ValueError("boom")
