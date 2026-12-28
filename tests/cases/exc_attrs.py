import sys, errno
try: open("nothing/here.txt")
except OSError as e: print(type(e).__name__, e, e.errno, e.strerror, e.filename, e.filename2, e.args)
for a in ((2, "msg"), (2, "msg", "f"), (13, "no", "a"), ("one",), (), (1, 2, 3, 4, 5, 6)):
    e = OSError(*a); print(type(e).__name__, repr(e), "|", e, "|", e.args, e.errno, e.strerror, e.filename, e.filename2)
class MyErr(OSError): pass
e = MyErr(2, "m", "file"); print(e, e.filename, repr(e)); e.filename = "other"; print(e)
e = ImportError("text", name="mod", path="/p"); print(e, e.name, e.path, e.msg, e.args); e = ImportError("t"); print(e.name, e.path, e.msg)
try: import nothing_abc
except ImportError as e: print(type(e).__name__, e, e.name, e.path, e.msg)
try: ImportError("t", nome=1)
except TypeError as e: print(type(e).__name__)
try: ValueError("t", name=1)
except TypeError as e: print(type(e).__name__)
print(sys.hexversion == sum(v << s for v, s in zip(sys.version_info[:3], (24, 16, 8))) + 0xf0, sys.exec_prefix is not None, sys.base_prefix == sys.prefix, sys.getrefcount([]) > 0, sys.int_info.bits_per_digit, sys.dont_write_bytecode in (True, False), sys.float_repr_style, sys.gettrace(), sys.api_version, sys.meta_path is not None)
import tempfile, os
d = tempfile.mkdtemp(); f = os.path.join(d, "a")
open(f, "x").close()
try: open(f, "x")
except FileExistsError as e: print(e.errno, e.strerror, e.filename == f)
class Kw(Exception):
    def __init__(self, *a, code=0): super().__init__(*a); self.code = code
print(Kw("m", code=5).code, Kw("m", code=5))
