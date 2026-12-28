import collections
import importlib
import os
import sys

import _viper


def get_data(package, resource):
    """Data files of packages are embedded in the executable."""
    m = importlib.import_module(package)
    with open(os.path.join(os.path.dirname(m.__file__), *resource.split("/")), "rb") as f:
        return f.read()


def extend_path(path, name): return path



class ModuleInfo(collections.namedtuple("ModuleInfo", "module_finder name ispkg")): pass


def iter_modules(path=None, prefix=""):
    """The modules of these folders that are part of the program."""
    if isinstance(path, str):
        raise ValueError("path must be None or list of paths to look for modules in")
    for folder in [os.path.dirname(sys.executable)] if path is None else path:
        for name, package in _viper.submodules(os.fspath(folder)) or ():
            yield ModuleInfo(None, prefix + name, package)


def walk_packages(path=None, prefix="", onerror=None):
    for info in iter_modules(path, prefix):
        yield info
        if info.ispkg:
            try:
                m = importlib.import_module(info.name)
            except ImportError:
                if onerror is not None:
                    onerror(info.name)
            except Exception:
                if onerror is None:
                    raise
                onerror(info.name)
            else:
                yield from walk_packages(getattr(m, "__path__", None) or [], info.name + ".", onerror)
