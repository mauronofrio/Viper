# inspect.getfile gives a path, even if the file itself is not shipped
import inspect, json.decoder, os
import modpkg.core
def f(): pass
async def g(): pass
class C:
    def m(self): pass
for x in (f, g, C, C.m, C().m, json.decoder, json.decoder.JSONDecoder, json.loads, modpkg, f.__code__):
    print(os.path.basename(inspect.getfile(x)))
print(f.__code__.co_firstlineno, g.__code__.co_firstlineno, C.m.__code__.co_firstlineno, f.__code__.co_name)
for x in (len, int, 3, os.sys):
    try: print(inspect.getfile(x))
    except TypeError as e: print(e)
