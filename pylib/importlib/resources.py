"""Data files of packages, embedded in the executable by the compiler."""
import _viper
import io
import os
import tempfile
from contextlib import contextmanager


class _File:
    def __init__(self, path): self._path = path

    @property
    def name(self): return self._path.rsplit("/", 1)[-1]

    def joinpath(self, *parts): return _File("/".join([self._path, *[str(p) for p in parts]]))
    def __truediv__(self, part): return self.joinpath(part)
    def __str__(self): return self._path
    def is_file(self): return _viper.resource(self._path) is not None

    def read_bytes(self):
        data = _viper.resource(self._path)
        if data is None:
            raise FileNotFoundError(2, f"No such file or directory: {self._path!r}")
        return data

    def read_text(self, encoding="utf-8", errors="strict"):
        return self.read_bytes().decode(encoding, errors).replace("\r\n", "\n")

    def open(self, mode="r", encoding="utf-8", errors="strict"):
        return io.BytesIO(self.read_bytes()) if "b" in mode else io.StringIO(self.read_text(encoding, errors))


def files(package):
    return _File((package if isinstance(package, str) else package.__name__).replace(".", "/"))


@contextmanager
def as_file(path):
    import pathlib
    name = tempfile.mktemp("-" + path.name)
    try:
        with open(name, "xb") as f:
            f.write(path.read_bytes())
        yield pathlib.Path(name)
    finally:
        try:
            os.remove(name)
        except OSError:
            pass


def path(package, resource): return as_file(files(package).joinpath(resource))
def read_text(package, resource, encoding="utf-8", errors="strict"): return files(package).joinpath(resource).read_text(encoding, errors)
def read_binary(package, resource): return files(package).joinpath(resource).read_bytes()
def open_text(package, resource, encoding="utf-8", errors="strict"): return files(package).joinpath(resource).open("r", encoding, errors)
def open_binary(package, resource): return files(package).joinpath(resource).open("rb")
def is_resource(package, name): return files(package).joinpath(name).is_file()
