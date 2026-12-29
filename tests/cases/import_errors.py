import os
import sys
print("subprocess" in sys.stdlib_module_names, "zz" in sys.stdlib_module_names, type(sys.stdlib_module_names).__name__)
def t(s):
    try: exec(s)
    except ImportError as e: print(e, e.name, e.path, e.name_from, e.args)
try: from sys import zz
except ImportError as e: print(e, e.name, e.path, e.name_from, e.args)
try: from os import zz
except ImportError as e: print(type(e).__name__, str(e).split("(")[0], e.name, type(e.path), e.name_from)
except ImportError as e: print(type(e).__name__, str(e).split("(")[0], e.name, type(e.path), e.name_from)
try: from itertools import zz
except ImportError as e: print(e, e.name, e.path, e.name_from, e.args)
try: import zzz.b
except ImportError as e: print(e, e.name, e.path, e.name_from, e.args)
except ImportError as e: print(e, e.name, e.path, e.name_from, e.args)
import itertools, _functools, functools, inspect, sys, time, _io, io, json
for m in (itertools, _functools, functools, sys, time, io, json):       # the others are files on some systems
    print(m.__name__, hasattr(m, "__file__"), end=" ")
    try: inspect.getfile(m); print("file")
    except TypeError as e: print(e)
try: import os.zz
except ImportError as e: print(e, e.name)
try: import json.zz
except ImportError as e: print(e, e.name)
try: import itertools.zz
except ImportError as e: print(e, e.name)
