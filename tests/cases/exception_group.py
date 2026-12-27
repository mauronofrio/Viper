g = ExceptionGroup("many", [ValueError("a"), TypeError("b"), ExceptionGroup("in", [OSError(1, "x")])])
print(g, len(g.exceptions), g.message, repr(g), isinstance(g, Exception), isinstance(g, ExceptionGroup))
a, b = g.split(ValueError); print(repr(a), repr(b)); print(g.subgroup(lambda e: isinstance(e, OSError)).exceptions[0].exceptions)
try: raise g
except ExceptionGroup as e: print("caught", e.args[0])
for bad in ([], [1]):
    try: ExceptionGroup("x", bad)
    except ValueError as e: print(e)
print(type(BaseExceptionGroup("m", [ValueError()])).__name__, type(BaseExceptionGroup("m", [KeyboardInterrupt()])).__name__)
