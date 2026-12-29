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


def simplegeneric(func):
    """Make a trivial single-dispatch generic function."""
    registry = {}

    def wrapper(*args, **kw):
        for t in type(args[0]).__mro__:
            if t in registry:
                return registry[t](*args, **kw)
        return func(*args, **kw)

    def register(typ, func=None):
        if func is None:
            return lambda f: register(typ, f)
        registry[typ] = func
        return func
    wrapper.__name__, wrapper.__doc__ = func.__name__, func.__doc__
    wrapper.__dict__.update(func.__dict__)
    wrapper.register = register
    return wrapper


def get_importer(path_item):
    """None: there are no modules in folders at run time, they are all in the executable."""


def iter_importers(fullname=""):
    import importlib.machinery as m
    if fullname.startswith("."):
        raise ImportError(f"Relative module name {fullname!r} not supported")
    if "." in fullname:
        importlib.import_module(fullname.rpartition(".")[0])
    yield from sys.meta_path or (m.BuiltinImporter, m.FrozenImporter, m.PathFinder)


def find_loader(fullname):
    import importlib.util
    if fullname.startswith("."):
        raise ImportError(f"Relative module name {fullname!r} not supported")
    spec = importlib.util.find_spec(fullname)
    return spec.loader if spec is not None else None


def get_loader(module_or_name):
    if module_or_name in sys.modules:
        module_or_name = sys.modules[module_or_name]
    name = module_or_name.__name__ if isinstance(module_or_name, type(sys)) else module_or_name
    return find_loader(name)
