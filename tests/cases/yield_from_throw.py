import sys
def inner():
    while True:
        try: x = yield "in"; print("got", x)
        except ValueError as e: print("inner caught", e); yield "handled"
        except KeyError: return "ret"
        finally: print("fin")
def outer():
    try: r = yield from inner(); print("result", r); yield "after"
    finally: print("outer fin")
g = outer(); print(next(g), g.send(1), g.throw(ValueError("v")), next(g), g.throw(KeyError()))
try: next(g)
except StopIteration as e: print("stop", e.value)
g = outer(); next(g); g.close(); print("closed")
def plain(): yield from [1, 2]
g = plain(); next(g)
try: g.throw(OSError("x"))
except OSError as e: print("through", e)
class It:
    def __iter__(self): return self
    def __next__(self): return 1
    def throw(self, *a): print("It.throw", type(a[0]).__name__); raise StopIteration("done")
    def close(self): print("It.close")
def d(): print((yield from It())); yield 5
g = d(); print(next(g), g.throw(ValueError)); g = d(); next(g); g.close()
def h():                                    # the handled exception belongs to the generator
    try: raise ValueError("mine")
    except ValueError:
        yield 1
        print(repr(sys.exc_info()[1]))
        try: raise
        except ValueError as e: yield repr(e)
    yield sys.exc_info()[1]
g = h(); next(g)
try: raise KeyError("other")
except KeyError: print(next(g), next(g), repr(sys.exc_info()[1]))
def s():
    try: raise ValueError("a")
    except ValueError: yield 1
g = s(); next(g); print(sys.exc_info()[1])
