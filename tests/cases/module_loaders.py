import importlib.util
import sys

find = importlib.util.find_spec
for s in (find("colorsys"), find("email"), find("email.mime"), find("sys"), find("no_such_x")):
    if s is None:
        print(None)
        continue
    name = s.name
    print(name, s.name, s.loader is not None, s.loader.is_package(name) if name != "sys" else "", s.parent)
s = importlib.util.find_spec("colorsys")
print(s.loader.get_filename("colorsys") == s.origin, s.loader.name, s.loader.path == s.origin, type(s.loader).__name__)
m = importlib.util.module_from_spec(s)
sys.modules["colorsys"] = m
s.loader.exec_module(m)
print(m.rgb_to_hsv(1, 0, 0), m.__name__)


def lazy(name):
    spec = importlib.util.find_spec(name)
    loader = importlib.util.LazyLoader(spec.loader)
    spec.loader = loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


assert find("quopri")
print(lazy("quopri").encodestring(b"a=b"))


class Words(bytearray): pass
print(Words(b"ab"), repr(Words()))
