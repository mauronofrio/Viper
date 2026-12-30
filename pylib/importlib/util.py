import _viper
import sys
import types
from importlib.machinery import BuiltinImporter, ModuleSpec, NamespaceLoader, SourceFileLoader

MAGIC_NUMBER = b"\xf3\r\r\n"


def resolve_name(name, package):
    if not name.startswith("."):
        return name
    if not package:
        raise ImportError(f"no package specified for {name!r} (required for relative module names)")
    rest = name.lstrip(".")
    parts = package.rsplit(".", len(name) - len(rest) - 1)
    if len(parts) < len(name) - len(rest):
        raise ImportError("attempted relative import beyond top-level package")
    return f"{parts[0]}.{rest}" if rest else parts[0]


def find_spec(name, package=None):
    """A spec if the module is part of the program, or one of the program's own finders knows it."""
    name = resolve_name(name, package)
    if name == "__main__":
        raise ValueError("__main__.__spec__ is None")
    package = _viper.is_package(name)
    if package is None:
        m = _viper.import_module(name)
        return _from_finders(name) if m is None else _spec(name, m)
    return _spec(name, _Compiled(name, package))


def _find_spec_from_path(name, path=None): return find_spec(name)


def _spec(name, module):
    path = getattr(module, "__path__", None)
    s = ModuleSpec(name, getattr(module, "__loader__", None) or _loader(name, module), origin=getattr(module, "__file__", None), is_package=path is not None)
    if path is not None:
        s.submodule_search_locations = list(path)
    s.has_location = s.origin is not None
    return s


def _loader(name, module):
    file = getattr(module, "__file__", None)
    return SourceFileLoader(name, file) if file is not None else NamespaceLoader() if hasattr(module, "__path__") else BuiltinImporter


def _from_finders(name):
    for f in sys.meta_path:
        find = getattr(f, "find_spec", None)
        s = None if find is None else find(name, None)
        if s is not None:
            return s
    return None


class _Compiled:
    """What there is to know of a module of the program that may not have run yet."""
    def __init__(self, name, package):
        path = _viper.virtual_path(name.replace(".", "/"))
        self.__file__ = _viper.virtual_path(name.replace(".", "/") + ("/__init__.py" if package else ".py"))
        if package:
            self.__path__ = [path]
        if package == 2:                                # a folder without __init__.py
            self.__file__ = None


def spec_from_loader(name, loader, *, origin=None, is_package=None):
    if origin is None:
        origin = getattr(loader, "_ORIGIN", None)
    located = not origin and hasattr(loader, "get_filename")
    if located:
        origin = loader.get_filename(name)
    if is_package is None:
        is_package = False
        if hasattr(loader, "is_package"):
            try:
                is_package = loader.is_package(name)
            except ImportError:
                is_package = None
    s = ModuleSpec(name, loader, origin=origin, is_package=is_package)
    s.has_location = located
    if located and is_package:
        s.submodule_search_locations.append(origin.replace("\\", "/").rpartition("/")[0])
    return s


def module_from_spec(spec):
    module = None
    if hasattr(spec.loader, "create_module"):
        module = spec.loader.create_module(spec)
    elif hasattr(spec.loader, "exec_module"):
        raise ImportError("loaders that define exec_module() must also define create_module()")
    elif spec.loader is None and spec.submodule_search_locations is None:
        _unsupported()
    if module is None:
        module = types.ModuleType(spec.name)
    if spec.loader is None:
        spec.loader = NamespaceLoader()
        module.__file__ = None
    if getattr(module, "__loader__", None) is None:
        module.__loader__ = spec.loader
    if getattr(module, "__package__", None) is None:
        module.__package__ = spec.parent
    module.__spec__ = spec
    if getattr(module, "__path__", None) is None and spec.submodule_search_locations is not None:
        module.__path__ = spec.submodule_search_locations
    if spec.has_location and getattr(module, "__file__", None) is None:
        module.__file__ = spec.origin
    return module


def _unsupported(*a, **k): raise NotImplementedError("loading Python files at run time is not supported by Viper")


cache_from_source = source_from_cache = _unsupported
_default = object()


def spec_from_file_location(name, location=None, *, loader=_default, submodule_search_locations=_default):
    import os
    if location is None:
        location = "<unknown>"
        if hasattr(loader, "get_filename"):
            try:
                location = loader.get_filename(name)
            except ImportError:
                pass
    else:
        location = os.path.abspath(os.fspath(location))
    spec = ModuleSpec(name, None if loader is _default else loader, origin=location)
    spec.has_location = True
    if loader is _default:
        if not location.endswith((".py", ".pyw") if sys.platform == "win32" else ".py"):
            return None
        loader = spec.loader = SourceFileLoader(name, location)
    if submodule_search_locations is not _default:
        spec.submodule_search_locations = submodule_search_locations
    elif hasattr(loader, "is_package"):
        try:
            if loader.is_package(name):
                spec.submodule_search_locations = []
        except ImportError:
            pass
    if spec.submodule_search_locations == [] and location:
        spec.submodule_search_locations.append(os.path.dirname(location))
    return spec


def source_hash(source_bytes):
    import _imp
    return _imp.source_hash(_imp.pyc_magic_number_token, source_bytes)


def decode_source(source_bytes):
    import io
    import tokenize
    f = io.BytesIO(source_bytes)
    return io.IncrementalNewlineDecoder(None, True).decode(source_bytes.decode(tokenize.detect_encoding(f.readline)[0]))


class LazyLoader:
    """A loader that runs the module when something asks for an attribute it does not have yet."""
    def __init__(self, loader):
        if not hasattr(loader, "exec_module"):
            raise TypeError("loader must define exec_module()")
        self.loader = loader

    @classmethod
    def factory(cls, loader):
        if not hasattr(loader, "exec_module"):
            raise TypeError("loader must define exec_module()")
        return lambda *args, **kwargs: cls(loader(*args, **kwargs))

    def create_module(self, spec): return self.loader.create_module(spec)

    def exec_module(self, module):
        loader = module.__loader__ = module.__spec__.loader = self.loader

        def load(name):
            if vars(module).get("__getattr__") is load:
                del module.__getattr__
                loader.exec_module(module)
            return getattr(module, name)
        module.__getattr__ = load
