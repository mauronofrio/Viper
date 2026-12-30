import _viper
import sys
from builtins import __import__


def import_module(name, package=None):
    if name.startswith("."):
        if not package:
            raise TypeError(f"the 'package' argument is required to perform a relative import for {name!r}")
        up = len(name) - len(name.lstrip("."))
        parts = package.split(".")
        name = ".".join(parts[:len(parts) - up + 1] + [name[up:]])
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
def reload(module): raise NotImplementedError("importlib.reload() is not supported by Viper")
