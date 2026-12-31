import _viper
import sys
from builtins import __import__


def import_module(name, package=None):
    if name.startswith("."):
        if not package:
            raise TypeError(f"the 'package' argument is required to perform a relative import for {name!r}")
        up = len(name) - len(name.lstrip("."))
        parts = package.split(".")
        if up > len(parts):
            raise ImportError("attempted relative import beyond top-level package")
        name = ".".join(parts[:len(parts) - up + 1] + ([name[up:]] if name[up:] else []))
    m = _viper.import_module(name)
    if m is None and name.startswith("encodings."):
        import codecs
        try:
            info = codecs.lookup(name[10:])
        except LookupError:
            info = None
        if info is not None:
            m = _Codec(name)
            m.IncrementalDecoder, m.IncrementalEncoder = info.incrementaldecoder, info.incrementalencoder
            m.getregentry = lambda: info
    if m is None and sys.meta_path:                     # the program's own finders
        from importlib.util import _from_finders, module_from_spec
        spec = _from_finders(name)
        if spec is not None:
            m = sys.modules[name] = module_from_spec(spec)
            try:
                spec.loader.exec_module(m)
            except BaseException:
                sys.modules.pop(name, None)
                raise
            m = sys.modules.get(name, m)
    if m is None:
        __import__(name)                                # says which part is missing
        raise ModuleNotFoundError(f"No module named {name!r}", name=name)
    return m


class _Codec:
    def __init__(self, name): self.__name__ = name


def invalidate_caches(): pass



def reload(module):
    """Runs the module again, in the namespace it has: what is in the executable, since the source is not there."""
    name = getattr(module, "__name__", None)
    if not isinstance(module, type(sys)) or name is None:
        raise TypeError("reload() argument must be a module")
    if sys.modules.get(name) is not module:
        raise ImportError(f"module {name} not in sys.modules", name=name)
    spec = module.__dict__.get("__spec__")
    if not _viper.run_again(module) and spec is not None and hasattr(spec.loader, "_file") and spec.loader._file():
        spec.loader.exec_module(module)
    return sys.modules[name]
