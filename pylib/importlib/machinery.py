"""Names of importlib.machinery; modules of a compiled program are inside the executable, so nothing here loads files."""
import sys

SOURCE_SUFFIXES = [".py", ".pyw"] if sys.platform == "win32" else [".py"]
BYTECODE_SUFFIXES = [".pyc"]
EXTENSION_SUFFIXES = [".pyd"] if sys.platform == "win32" else [".so"]


def all_suffixes(): return SOURCE_SUFFIXES + BYTECODE_SUFFIXES + EXTENSION_SUFFIXES


class ModuleSpec:
    def __init__(self, name, loader, *, origin=None, loader_state=None, is_package=None):
        self.name, self.loader, self.origin, self.loader_state = name, loader, origin, loader_state
        self.submodule_search_locations = [] if is_package else None
        self.cached, self.has_location = None, False

    @property
    def parent(self): return self.name.rpartition(".")[0] if self.submodule_search_locations is None else self.name

    def __repr__(self): return f"ModuleSpec(name={self.name!r}, loader={self.loader!r})"


class BuiltinImporter: pass
class FrozenImporter: pass
class PathFinder: pass
class FileFinder: pass
class SourceFileLoader: pass
class SourcelessFileLoader: pass
class ExtensionFileLoader: pass
