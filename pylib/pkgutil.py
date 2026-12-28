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


def resolve_name(name):
    import re
    dotted_words = r'(?!\d)(\w+)(\.(?!\d)(\w+))*'
    m = re.match(f'^(?P<pkg>{dotted_words})(?P<cln>:(?P<obj>{dotted_words})?)?$', name)
    if not m:
        raise ValueError(f'invalid format: {name!r}')
    gd = m.groupdict()
    if gd.get('cln'):
        # there is a colon - a one-step import is all that's needed
        mod = importlib.import_module(gd['pkg'])
        parts = gd.get('obj')
        parts = parts.split('.') if parts else []
    else:
        # no colon - have to iterate to find the package boundary
        parts = name.split('.')
        modname = parts.pop(0)
        # first part *must* be a module/package.
        mod = importlib.import_module(modname)
        while parts:
            p = parts[0]
            s = f'{modname}.{p}'
            try:
                mod = importlib.import_module(s)
                parts.pop(0)
                modname = s
            except ImportError:
                break
    # if we reach this point, mod is the module, already imported, and
    # parts is the list of parts in the object hierarchy to be traversed, or
    # an empty list if just the module is wanted.
    result = mod
    for p in parts:
        result = getattr(result, p)
    return result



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
