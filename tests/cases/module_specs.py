import importlib.util, json.decoder, os
import modpkg, nspkg

for n in ("json", "json.decoder", "nothing_here", "modpkg", "nspkg"):
    s = importlib.util.find_spec(n)
    print(n, s and (s.name, os.path.basename(s.origin or "-"), s.parent, s.has_location, [os.path.basename(p) for p in s.submodule_search_locations or []]))

print(importlib.util.find_spec(".decoder", "json").name)
for a in (("__main__",), (".x",)):
    try:
        importlib.util.find_spec(*a)
    except (ValueError, ImportError) as e:
        print(type(e).__name__, e)
