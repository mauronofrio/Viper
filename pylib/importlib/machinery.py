"""Names of importlib.machinery; modules of a compiled program are inside the executable, so nothing here loads files."""
import _viper
import sys

SOURCE_SUFFIXES = [".py", ".pyw"] if sys.platform == "win32" else [".py"]
BYTECODE_SUFFIXES = DEBUG_BYTECODE_SUFFIXES = OPTIMIZED_BYTECODE_SUFFIXES = [".pyc"]
EXTENSION_SUFFIXES = [".pyd"] if sys.platform == "win32" else [".so"]
if sys.platform == "win32":
    class WindowsRegistryFinder: pass


def all_suffixes(): return SOURCE_SUFFIXES + BYTECODE_SUFFIXES + EXTENSION_SUFFIXES


class ModuleSpec:
    def __init__(self, name, loader, *, origin=None, loader_state=None, is_package=None):
        self.name, self.loader, self.origin, self.loader_state = name, loader, origin, loader_state
        self.submodule_search_locations = [] if is_package else None
        self.cached, self._set_fileattr = None, False

    def __repr__(self):
        args = [f"name={self.name!r}", f"loader={self.loader!r}"]
        if self.origin is not None:
            args.append(f"origin={self.origin!r}")
        if self.submodule_search_locations is not None:
            args.append(f"submodule_search_locations={self.submodule_search_locations}")
        return f"{self.__class__.__name__}({', '.join(args)})"

    def __eq__(self, o):
        try:
            return (self.name, self.loader, self.origin, self.submodule_search_locations, self.cached, self.has_location) == (o.name, o.loader, o.origin, o.submodule_search_locations, o.cached, o.has_location)
        except AttributeError:
            return NotImplemented

    @property
    def parent(self): return self.name.rpartition(".")[0] if self.submodule_search_locations is None else self.name

    @property
    def has_location(self): return self._set_fileattr

    @has_location.setter
    def has_location(self, value): self._set_fileattr = bool(value)


class BuiltinImporter:
    @staticmethod
    def create_module(spec): return _viper.import_module(spec.name)
    @staticmethod
    def exec_module(module): pass
    @classmethod
    def is_package(cls, fullname): return False
    @classmethod
    def get_code(cls, fullname): return None
    @classmethod
    def get_source(cls, fullname): return None


class FrozenImporter: pass
class PathFinder: pass
class FileFinder: pass
class SourceFileLoader:
    """Of a module that is in the executable. It runs once, when it is asked for the first time."""

    def __init__(self, fullname, path): self.name, self.path = fullname, path
    def __eq__(self, other): return self.__class__ == other.__class__ and self.__dict__ == other.__dict__
    def __hash__(self): return hash(self.name) ^ hash(self.path)

    def _mine(self, name):
        if name is not None and name != self.name:
            raise ImportError(f"loader for {self.name} cannot handle {name}", name=name)

    def create_module(self, spec):
        m = _viper.import_module(self.name)
        if m is None:
            raise NotImplementedError("a compiled program cannot load Python files")
        return m

    def exec_module(self, module): pass

    def is_package(self, fullname):
        self._mine(fullname)
        return bool(_viper.is_package(self.name))

    def get_filename(self, name=None):
        self._mine(name)
        return self.path

    def get_data(self, path):
        with open(path, "rb") as f:
            return f.read()

    def get_code(self, fullname): return None
    def get_source(self, fullname): raise ImportError("source not available through get_data()", name=fullname)


class SourcelessFileLoader: pass
class ExtensionFileLoader: pass
class NamespaceLoader: pass
class AppleFrameworkLoader(ExtensionFileLoader): pass
