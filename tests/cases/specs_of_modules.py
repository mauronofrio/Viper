import json, sys, types, os.path, xml.dom
import json.decoder as jd
print(json.__spec__.name, json.__spec__.parent, jd.__spec__.name, jd.__spec__.parent, xml.dom.__spec__.name, len(json.__spec__.submodule_search_locations), jd.__spec__.submodule_search_locations, json.__spec__.has_location)
print(types.ModuleType("x").__spec__, sys.modules["__main__"].__spec__, sys.__spec__.name, getattr(json, "__spec__") is json.__spec__, hasattr(json, "__spec__"))
m = types.ModuleType("y"); m.__spec__ = json.__spec__; print(m.__spec__.name)
