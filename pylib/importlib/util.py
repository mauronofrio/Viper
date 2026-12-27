import _viper


class _Spec:
    def __init__(self, name): self.name, self.origin, self.loader = name, None, None


def find_spec(name, package=None):
    """A spec if the module is part of the program. Unlike CPython this also runs the module."""
    return None if _viper.import_module(name) is None else _Spec(name)


def _unsupported(*a, **k): raise NotImplementedError("loading Python files at run time is not supported by Viper")


cache_from_source = source_from_cache = spec_from_file_location = module_from_spec = spec_from_loader = _unsupported
MAGIC_NUMBER = b"\0\0\r\n"
