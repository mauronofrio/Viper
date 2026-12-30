"""importlib.reload runs a module again in the namespace it has."""
import importlib, sys, types, os, tempfile, importlib.util
import modpkg, modpkg.core as core

old = core.Base
core.state["n"] = 5
core.helper(3)
core.extra = "stays"
again = importlib.reload(core)
print(again is core, core.state, core.total, core.extra, core.Base is old, modpkg.Base is old, modpkg.hp is core.helper)
print(core.helper(2), modpkg.hp(1), core.total, old().hello(), sys.modules["modpkg.core"] is core)
print(importlib.reload(modpkg) is modpkg, modpkg.Base is core.Base, modpkg.VERSION)
import json
print(importlib.reload(json) is json, json.dumps([1]), importlib.reload(sys) is sys)
for bad in (5, "json", types.ModuleType("none")):
    try:
        importlib.reload(bad)
    except (TypeError, ImportError) as e:
        print(type(e).__name__, e)

with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "settings_x.py")
    with open(path, "w") as f:
        f.write("A = 1\nB = 2\n")
    spec = importlib.util.spec_from_file_location("settings_x", path)
    m = sys.modules["settings_x"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    print(m.A, m.B)
    with open(path, "w") as f:
        f.write("A = 100\n")
    spec.loader.exec_module(m)
    print(m.A, m.B)
