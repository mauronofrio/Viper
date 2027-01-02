"""Data files of packages. They are embedded in the executable, and `open`, `os` and `pathlib` find them next to it."""
import atexit
import os
import pathlib
import tempfile
from contextlib import contextmanager

import _viper

__all__ = ["Package", "Anchor", "as_file", "files", "contents", "is_resource", "open_binary", "open_text", "path", "read_binary", "read_text"]
Package = Anchor = object


def files(anchor=None):
    if anchor is None:
        raise NotImplementedError("Viper: files() needs the package")
    if isinstance(anchor, str):
        where = _viper.virtual_path(anchor.replace(".", "/"))
        if os.path.isdir(where):
            return pathlib.Path(where)
        from importlib import import_module
        anchor = import_module(anchor)
    return pathlib.Path(os.path.dirname(anchor.__file__))


@contextmanager
def as_file(path):
    """A real file, also for programs and libraries that do not see the embedded ones."""
    if _viper.resource(str(path)) is None:
        yield path
        return
    name = tempfile.mktemp("-" + path.name)        # until the end: where packages are files, their path is good after the `with` too
    with open(name, "xb") as f:
        f.write(path.read_bytes())
    atexit.register(_remove, name)
    yield pathlib.Path(name)


def _remove(name):
    try:
        os.remove(name)
    except OSError:
        pass


def path(anchor, *names): return as_file(files(anchor).joinpath(*names))
def read_text(anchor, *names, encoding="utf-8", errors="strict"): return files(anchor).joinpath(*names).read_text(encoding, errors)
def read_binary(anchor, *names): return files(anchor).joinpath(*names).read_bytes()
def open_text(anchor, *names, encoding="utf-8", errors="strict"): return files(anchor).joinpath(*names).open("r", encoding=encoding, errors=errors)
def open_binary(anchor, *names): return files(anchor).joinpath(*names).open("rb")
def is_resource(anchor, *names): return files(anchor).joinpath(*names).is_file()
def contents(anchor, *names): return (p.name for p in files(anchor).joinpath(*names).iterdir())
