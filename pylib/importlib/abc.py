"""The abstract classes of importlib: a program can write its own finders and loaders with them."""
import abc


class Loader(metaclass=abc.ABCMeta):
    def create_module(self, spec): return None

    def load_module(self, fullname):
        if not hasattr(self, "exec_module"):
            raise ImportError
        import sys
        from importlib.util import module_from_spec, spec_from_loader
        m = sys.modules.get(fullname)
        if m is None:
            m = sys.modules[fullname] = module_from_spec(spec_from_loader(fullname, self))
        self.exec_module(m)
        return sys.modules.get(fullname, m)


class MetaPathFinder(metaclass=abc.ABCMeta):
    def invalidate_caches(self): pass


class PathEntryFinder(metaclass=abc.ABCMeta):
    def invalidate_caches(self): pass


class ResourceLoader(Loader):
    @abc.abstractmethod
    def get_data(self, path): raise OSError


def _no_code(*a): raise NotImplementedError("running Python source as a module is not supported by Viper")


class InspectLoader(Loader):
    def is_package(self, fullname): raise ImportError
    def get_code(self, fullname): _no_code()

    @abc.abstractmethod
    def get_source(self, fullname): raise ImportError
    source_to_code = staticmethod(_no_code)
    def exec_module(self, module): _no_code()


class ExecutionLoader(InspectLoader):
    @abc.abstractmethod
    def get_filename(self, fullname): raise ImportError


class FileLoader(ResourceLoader, ExecutionLoader):
    def __init__(self, fullname, path): self.name, self.path = fullname, path
    def __eq__(self, other): return self.__class__ == other.__class__ and self.__dict__ == other.__dict__
    def __hash__(self): return hash(self.name) ^ hash(self.path)
    def get_filename(self, name=None): return self.path

    def get_data(self, path):
        with open(path, "rb") as f:
            return f.read()


class SourceLoader(ResourceLoader, ExecutionLoader):
    def path_mtime(self, path):
        if self.path_stats.__func__ is SourceLoader.path_stats:
            raise OSError
        return int(self.path_stats(path)["mtime"])

    def path_stats(self, path):
        if self.path_mtime.__func__ is SourceLoader.path_mtime:
            raise OSError
        return {"mtime": self.path_mtime(path)}

    def set_data(self, path, data): pass

    def is_package(self, fullname):
        name = self.get_filename(fullname).replace("\\", "/").rpartition("/")[2]
        return name.rpartition(".")[0] == "__init__" and fullname.rpartition(".")[2] != "__init__"

    def get_source(self, fullname):
        from importlib.util import decode_source
        try:
            return decode_source(self.get_data(self.get_filename(fullname)))
        except OSError as e:
            raise ImportError("source not available through get_data()", name=fullname) from e


from importlib.resources.abc import ResourceReader, Traversable, TraversableResources  # noqa: E402
