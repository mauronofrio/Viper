import importlib
import os


def get_data(package, resource):
    """Data files of packages are embedded in the executable."""
    m = importlib.import_module(package)
    with open(os.path.join(os.path.dirname(m.__file__), *resource.split("/")), "rb") as f:
        return f.read()


def extend_path(path, name): return path
def iter_modules(path=None, prefix=""): return iter(())
def walk_packages(path=None, prefix="", onerror=None): return iter(())
