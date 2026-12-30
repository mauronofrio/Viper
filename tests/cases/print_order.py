# print writes each value as it goes
import io
class A:
    def __str__(self): print("inner"); return "A"
class Bad:
    def __str__(self): raise ValueError("no")
print("x", A(), "y", sep="-")
try: print("before", Bad(), "after")
except ValueError as e: print("|", e)
o = io.StringIO()
try: print("before", Bad(), "after", file=o)
except ValueError as e: print(repr(o.getvalue()))
class W:
    def write(self, s): calls.append(s)
calls = []; print("a", 1, A(), sep=", ", end="!", file=W()); print(calls); calls = []; print(file=W()); print(calls)
