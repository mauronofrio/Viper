"""What reads the data files of a package. Those of the program are pathlib.Path objects."""
import abc
import pathlib


class Traversable(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def iterdir(self): pass

    def read_bytes(self):
        with self.open("rb") as f:
            return f.read()

    def read_text(self, encoding=None):
        with self.open(encoding=encoding) as f:
            return f.read()

    @abc.abstractmethod
    def is_dir(self): pass

    @abc.abstractmethod
    def is_file(self): pass

    def joinpath(self, *descendants):
        if not descendants:
            return self
        names = [n for d in descendants for n in str(d).replace("\\", "/").split("/")]
        for t in self.iterdir():
            if t.name == names[0]:
                return t.joinpath(*names[1:])
        raise TraversalError("Target not found during traversal.", names[0], [])

    def __truediv__(self, child): return self.joinpath(child)

    @abc.abstractmethod
    def open(self, mode="r", *args, **kwargs): pass

    @property
    @abc.abstractmethod
    def name(self): pass


class TraversalError(Exception): pass


Traversable.register(pathlib.Path)


class ResourceReader(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def open_resource(self, resource): raise FileNotFoundError

    @abc.abstractmethod
    def resource_path(self, resource): raise FileNotFoundError

    @abc.abstractmethod
    def is_resource(self, path): raise FileNotFoundError

    @abc.abstractmethod
    def contents(self): raise FileNotFoundError


class TraversableResources(ResourceReader):
    @abc.abstractmethod
    def files(self): pass

    def open_resource(self, resource): return self.files().joinpath(resource).open("rb")
    def resource_path(self, resource): raise FileNotFoundError(resource)
    def is_resource(self, path): return self.files().joinpath(path).is_file()
    def contents(self): return (item.name for item in self.files().iterdir())
