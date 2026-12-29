import abc
import errno
import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys

print(importlib.util.resolve_name("os", None), importlib.util.resolve_name(".b", "a"), importlib.util.resolve_name("..c.d", "a.b"), importlib.util.resolve_name(".", "a.b"))
for bad in ((".x", ""), ("...x", "a.b")):
    try:
        print(importlib.util.resolve_name(*bad))
    except ImportError as e:
        print(e)
print([importlib.util.source_hash(b).hex() for b in (b"", b"a", b"12345678", b"some longer text here" * 3)])
print(repr(importlib.util.decode_source("# coding: latin-1\r\nx = 'é'\r\n".encode("latin-1"))))


class Loader(importlib.abc.Loader):
    def create_module(self, spec): return None

    def exec_module(self, module):
        print("run", module.__name__)
        module.answer = 42

    def is_package(self, name): return name == "pack"


for name in ("made", "pack"):
    spec = importlib.util.spec_from_loader(name, Loader(), origin="nowhere")
    m = importlib.util.module_from_spec(spec)
    print(m.__name__, m.__spec__ is spec, repr(m.__package__), getattr(m, "__path__", None), spec.has_location, spec.parent, hasattr(m, "answer"))
    spec.loader.exec_module(m)
    print(m.answer, spec == importlib.util.spec_from_loader(name, spec.loader, origin="nowhere"), spec == 3)
print(importlib.machinery.ModuleSpec("a.b", None), importlib.machinery.ModuleSpec("a.b", None, origin="x", is_package=True), importlib.machinery.ModuleSpec("a.b", None).parent)


class Finder:
    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name.startswith("magic_"):
            return importlib.util.spec_from_loader(name, Loader())


sys.meta_path.append(Finder)
print(importlib.import_module("magic_one").answer, "magic_one" in sys.modules, importlib.util.find_spec("magic_two").name)
sys.meta_path.remove(Finder)
print(importlib.util.find_spec("magic_three"))
spec = importlib.util.spec_from_loader("late", importlib.util.LazyLoader(Loader()))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print("not yet")
print(m.answer, type(m).__name__)


class A(abc.ABC):
    @abc.abstractclassmethod
    def f(cls): pass

    @abc.abstractstaticmethod
    def g(): pass


try:
    A()
except TypeError as e:
    print(e)
print(errno.errorcode[errno.ENOENT], len(errno.errorcode) > 60, errno.EINVAL, hasattr(errno, "WSAECONNRESET") == (sys.platform == "win32"))
