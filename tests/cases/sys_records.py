import os
import sys
import time

for n in ("hash_info","flags","float_info","int_info","thread_info","version_info"):
    x = getattr(sys, n)
    print(n, type(x).__name__, type(x).__module__, isinstance(x, tuple))
    try: print(len(x), tuple(x)[:3], repr(x)[:70 if n == 'flags' else 400])
    except Exception as e: print("ERR", type(e).__name__, e)
print(sys.get_asyncgen_hooks(), sys.get_asyncgen_hooks().firstiter)
print(sys.flags.optimize, sys.flags.safe_path, sys.float_info.dig, sys.int_info[0])
try: sys.flags.debug = 1
except AttributeError as e: print(e)
print(type(time.localtime()), type(os.stat(".")), type(os.times()), type(os.get_terminal_size) , type(os.stat("."))((1,)*10))
