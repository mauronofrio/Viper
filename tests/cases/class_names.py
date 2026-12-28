# Renaming a class shows everywhere.
import re, sqlite3
class A: pass
class E(Exception): pass
def show(f):
    try: print(re.sub(" at 0x.*>", ">", repr(f())))
    except Exception as e: print(type(e).__name__, e)
A.__module__ = "zz"; show(lambda: A); show(A); print(A.__module__, A.__qualname__, A.__name__)
A.__qualname__ = "Out.A"; show(lambda: A); show(A); print(A.__qualname__, A.__name__, A().__class__.__qualname__)
A.__name__ = "B"; show(lambda: A); print(A.__qualname__, A.__name__)
for n in ("__name__", "__qualname__"): show(lambda: setattr(A, n, 5))
print(A.__name__, A.__qualname__, "__qualname__" in vars(A), vars(A)["__module__"])
class C(A): pass
print(C.__module__, C.__qualname__); show(lambda: setattr(int, "__module__", "x")); show(lambda: sqlite3.Cursor)
E.__module__ = "pkg"; show(lambda: E)
