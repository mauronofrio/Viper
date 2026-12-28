import _viper


class _Spec:
    def __init__(self, name, module):
        self.name, self.loader, self.loader_state, self.cached = name, getattr(module, "__loader__", None), None, None
        self.origin = getattr(module, "__file__", None)
        self.has_location = self.origin is not None
        path = getattr(module, "__path__", None)
        self.submodule_search_locations = None if path is None else list(path)
        self.parent = name if path is not None else name.rpartition(".")[0]

    def __repr__(self): return f"ModuleSpec(name={self.name!r}, loader={self.loader!r}, origin={self.origin!r})"


def find_spec(name, package=None):
    """A spec if the module is part of the program. Unlike CPython this also runs the module."""
    if name.startswith("."):
        if not package:
            raise ImportError(f"no package specified for {name!r} (required for relative module names)", name=name)
        dots = len(name) - len(name.lstrip("."))
        base = package.split(".")
        name = ".".join(base[:len(base) - dots + 1] + ([name[dots:]] if name[dots:] else []))
    if name == "__main__":
        raise ValueError("__main__.__spec__ is None")
    m = _viper.import_module(name)
    return None if m is None else _Spec(name, m)


def _unsupported(*a, **k): raise NotImplementedError("loading Python files at run time is not supported by Viper")


cache_from_source = source_from_cache = spec_from_file_location = module_from_spec = spec_from_loader = _unsupported
MAGIC_NUMBER = b"\0\0\r\n"
