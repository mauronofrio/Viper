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
class PathFinder:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        from importlib.util import find_spec
        return find_spec(fullname)

    @staticmethod
    def invalidate_caches(): pass


class FileFinder: pass
def _interpreter():
    """It is in the programs that name SourceFileLoader or spec_from_file_location."""
    m = _viper.import_module("_pyexec")
    if m is None:
        raise NotImplementedError("this program was built without the interpreter that loads Python files: name importlib.util.spec_from_file_location in your code to include it")
    return m


class SourceFileLoader:
    """Of a module that is in the executable, which runs once, when it is asked for the first time; or of a file, which is interpreted."""

    def __init__(self, fullname, path): self.name, self.path = fullname, path
    def __eq__(self, other): return self.__class__ == other.__class__ and self.__dict__ == other.__dict__
    def __hash__(self): return hash(self.name) ^ hash(self.path)

    def _mine(self, name):
        if name is not None and name != self.name:
            raise ImportError(f"loader for {self.name} cannot handle {name}", name=name)

    def create_module(self, spec):
        return None if self._file() else _viper.import_module(self.name)

    def _file(self):
        """Whether it is of a file outside of the program."""
        return _viper.is_package(self.name) is None or self.path != _viper.virtual_path(self.name.replace(".", "/") + ("/__init__.py" if _viper.is_package(self.name) else ".py"))

    def exec_module(self, module):
        if self._file():
            _interpreter().exec(self.get_code(self.name), module.__dict__)

    def is_package(self, fullname):
        self._mine(fullname)
        if self._file():
            file = self.path.replace("\\", "/").rpartition("/")[2]
            return file.rpartition(".")[0] == "__init__" and self.name.rpartition(".")[2] != "__init__"
        return bool(_viper.is_package(self.name))

    def get_filename(self, name=None):
        self._mine(name)
        return self.path

    def get_data(self, path):
        with open(path, "rb") as f:
            return f.read()

    def get_code(self, fullname): return _interpreter().compile(self.get_data(self.path), self.path, "exec") if self._file() else None

    def get_source(self, fullname):
        self._mine(fullname)
        if not self._file():
            raise ImportError("source not available through get_data()", name=fullname)
        from importlib.util import decode_source
        return decode_source(self.get_data(self.path))


class SourcelessFileLoader: pass
class ExtensionFileLoader: pass
class NamespaceLoader: pass
class AppleFrameworkLoader(ExtensionFileLoader): pass
