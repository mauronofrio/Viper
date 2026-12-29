import collections.abc
import types


def show(f, *a, **k):
    try: print(repr(f(*a, **k)))
    except BaseException as e: print(type(e).__name__, e)


EG, BEG = ExceptionGroup, BaseExceptionGroup
for args in ((), ("no errors",), ([ValueError("no msg")],), ("m", [1], 5), (MemoryError(), []), ("m", 5), ("m", None), ("m", {ValueError(42)}), ("m", []), ("m", [5]), ("m", [ValueError("x"), "not an exc"]), ("m", [ValueError, 1])):
    show(EG, *args)
show(EG, "m", [KeyboardInterrupt()])
show(BEG, "m", [KeyboardInterrupt()])
show(BEG, "m", [ValueError()])
show(EG, "m", [ValueError()], x=5)
show(EG, "test", collections.deque([ValueError(1), TypeError(2)]))
print(type(EG[ValueError]), BEG[int])
g = EG("eg", [ValueError(1), TypeError("int"), EG("in", [ValueError(2)])])
print(g, g.message, g.exceptions, g.args, g.__dict__)
show(setattr, g, "exceptions", ())
show(setattr, g, "message", "x")
show(delattr, g, "message")
for bad in (5, [ValueError], (ValueError, 5), int, (ValueError, TypeError()), None):
    show(g.split, bad)
    show(g.subgroup, bad)
print(g.split(ValueError), g.split((TypeError, KeyError)), g.split(EG), g.split(KeyError))
seen = []
g.split(lambda e: seen.append(type(e).__name__))
print(seen)
seen.clear()
g.subgroup(lambda e: (seen.append(type(e).__name__), isinstance(e, TypeError))[1])
print(seen)


def fail(e, cause=None):
    try: raise e from cause
    except BaseException as x: return x


g = fail(EG("eg", [fail(ValueError(1)), fail(OSError(3))]), IndexError("why"))
g.add_note("n1")
a, b = g.split(ValueError)
for x in a, b:
    print(repr(x), x.__cause__ is g.__cause__, x.__context__, x.__suppress_context__, x.__traceback__ is g.__traceback__, x.__notes__, x.__notes__ is g.__notes__)
g.__notes__ = 123
print(hasattr(g.split(ValueError)[0], "__notes__"))
g.__notes__ = ("a", "b")
print(g.split(ValueError)[0].__notes__)


class Own(EG):
    def __new__(cls, message, excs, code):
        obj = super().__new__(cls, message, excs)
        obj.code = code
        return obj
    def derive(self, excs): return type(self)(self.message, excs, self.code)


o = Own("m", [ValueError(1), KeyError(2)], 42)
print(o, o.args, o.code, repr(o), [type(x).__name__ + str(x.code) for x in o.split(ValueError)])


class Init(EG):
    def __init__(self, message, excs, code): self.code = code


show(Init, "m", [ValueError()], 3)


class Bad(EG):
    def derive(self, excs): return 42


show(Bad("m", [ValueError(1), KeyError(2)]).split, ValueError)
print(Bad("m", [ValueError(1)]).split(EG))


class Plain(EG): pass


p = Plain("m", [ValueError(1), KeyError(2)])
print([type(x).__name__ for x in p.split(ValueError)])
class KEG(BEG, KeyboardInterrupt): pass
show(KEG, "m", [ValueError()])
class Exc(BEG, ValueError): pass
show(Exc, "m", [KeyboardInterrupt()])


# except*: what is raised again and what is new
def star(exc, act):
    try:
        try: raise exc
        except* ValueError as e: act(e)
    except BaseException as x:
        return x


def again(e): raise e
def new(e): raise KeyError("new")
def new_from(e): raise KeyError("new") from e
for act in again, new, new_from, lambda e: None:
    x = star(EG("top", [ValueError(1), EG("low", [ValueError(2), TypeError(3)])]), act)
    print(repr(x), repr(x.__cause__), repr(x.__context__))
    x = star(ValueError("naked"), act)
    print(repr(x), x and repr(x.__context__))
deep = ValueError(0)
for i in range(300): deep = EG("e", [deep])
print(deep.split(ValueError)[0] is not None)
