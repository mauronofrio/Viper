import asyncio
def t(exc, *hs):
    try:
        try: raise exc
        except* ValueError as e: print("V", type(e).__name__, repr(e), hs[0](e) if hs else "")
        except* (TypeError, KeyError) as e: print("TK", repr(e)); hs and hs[1](e)
        else: print("else")
        finally: print("fin")
    except BaseException as e: print("out", repr(e), repr(e.__context__) if hs else "")
G = ExceptionGroup
t(G("g", [ValueError(1), TypeError(2), OSError(3)])); t(ValueError("naked")); t(OSError("naked2")); t(G("n", [G("in", [ValueError(1), KeyError(2)]), ValueError(3), G("x", [OSError(4)])]))
def boom(e): raise RuntimeError("new")
def same(e): raise
t(G("g", [ValueError(1), TypeError(2)]), boom, lambda e: 0); t(G("g", [ValueError(1), TypeError(2), OSError(3)]), boom, boom)
def bare(exc):
    try:
        try: raise exc
        except* ValueError: raise
        except* TypeError as e: raise KeyError("k") from e
    except BaseException as e: print("bare", repr(e), [repr(x.__cause__) for x in getattr(e, "exceptions", ())])
bare(G("g", [ValueError(1), OSError(2)])); bare(G("g", [ValueError(1), TypeError(2), G("d", [ValueError(3), OSError(4)])])); bare(ValueError(5)); bare(G("g", [TypeError(1)]))
def none():
    try: x = 1
    except* ValueError: print("no")
    else: print("else ok")
none()
try:
    try: raise G("a", [ValueError(1)])
    except* ExceptionGroup: pass
except TypeError as e: print(e)
def loop():
    r = []
    for i in range(3):
        try:
            if i: raise G("l", [ValueError(i)])
        except* ValueError as e: r += e.exceptions
    return r
print(loop())
class MyG(ExceptionGroup):
    def derive(self, x): return MyG(self.message, x)
try: raise MyG("my", [ValueError(1), TypeError(2)])
except* ValueError as e: print(type(e).__name__, e.exceptions)
except* TypeError as e: print(type(e).__name__, e)
e = G("notes", [ValueError(1), TypeError(2)]); e.add_note("n1"); m, r = e.split(ValueError); print(m.__notes__, r.__notes__, e.subgroup(lambda x: isinstance(x, TypeError)))
async def a():
    async def f(x): await asyncio.sleep(0); raise x
    try:
        async with asyncio.TaskGroup() as tg: tg.create_task(f(ValueError("t1"))); tg.create_task(f(TypeError("t2")))
    except* ValueError as e: await asyncio.sleep(0); print("async", e.exceptions)
    except* TypeError as e: print("async", e.exceptions)
asyncio.run(a())
try: raise BaseExceptionGroup("b", [KeyboardInterrupt(), ValueError(1)])
except* KeyboardInterrupt as e: print(type(e).__name__, repr(e))
except* Exception as e: print(type(e).__name__, repr(e))
