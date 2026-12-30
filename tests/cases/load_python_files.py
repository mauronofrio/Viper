import importlib.util, importlib.machinery, sys, os, tempfile, json, dataclasses
def t(n, f, *a, **k):
    try: print(n, repr(f(*a, **k)).replace(d, "D").replace("\\\\", "/"))
    except BaseException as e: print(n, type(e).__name__, str(e).replace("\\\\", "\\").replace(d, "D").replace("\\\\", "/"))
USED = dataclasses.dataclass, json.dumps
d = os.path.realpath(tempfile.mkdtemp()); p = os.path.join(d, "plugin.py")
open(p, "w", encoding="utf-8").write('''"""A plugin."""
import json
from dataclasses import dataclass
NAME = "più"
@dataclass
class Point:
    x: int
    y: int = 2
    def total(self): return self.x + self.y
def run(*a, **k): return json.dumps([a, k])
def gen(n):
    for i in range(n): yield i * i
where = __file__, __name__, __package__, __spec__.name
''')
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
m = load("plugin", p); print(m.NAME, m.run(1, a=2), m.Point(3).total(), m.Point(1), list(m.gen(4)), m.__doc__, m.where[1:], m.where[0] == p, m.__name__, m.__spec__.has_location, m.run.__module__)
s = importlib.util.spec_from_file_location("a.b", p); print(type(s.loader).__name__, s.parent, s.origin == p, s.submodule_search_locations, s.loader.is_package("a.b"), s.loader.get_filename() == p)
t(1, load, "nope", os.path.join(d, "nope.py")); t(2, importlib.util.spec_from_file_location, "x", os.path.join(d, "x.txt")); open(os.path.join(d, "bad.py"), "w").write("x = = 1\n"); t(3, lambda: load("bad", os.path.join(d, "bad.py")) and 0)
os.mkdir(os.path.join(d, "pk")); open(os.path.join(d, "pk", "__init__.py"), "w").write("V = 1\n"); q = load("pk", os.path.join(d, "pk", "__init__.py")); print(q.V, [x.replace(d, "D").replace("\\", "/") for x in q.__path__], q.__package__)
l = importlib.machinery.SourceFileLoader("plug2", p); x = importlib.util.module_from_spec(importlib.util.spec_from_loader("plug2", l)); l.exec_module(x); print(x.NAME, l.get_data(p)[:3], l.get_source("plug2")[:15]); open(os.path.join(d, "err.py"), "w").write("a = 1\nb = a / 0\n"); t(4, load, "err", os.path.join(d, "err.py"))
print(importlib.machinery.PathFinder.find_spec("no_such_module_x"), importlib.machinery.PathFinder.find_spec("json").name)
import shutil; shutil.rmtree(d)
ns, loc = {}, {}; exec('"""text\n   more\n   """\nx = __doc__', ns, loc); print(loc, "__doc__" in ns); ns = {}; exec("x = 1", ns); print("__doc__" in ns); ns = {}; exec("'one'", ns); print(ns["__doc__"])
