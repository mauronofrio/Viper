import importlib
import _viper


def get_data(package, resource):
    """Data files of packages are embedded in the executable."""
    m = importlib.import_module(package)
    path = package.replace(".", "/") + "/" + resource
    data = _viper.resource(path)
    if data is None:
        raise FileNotFoundError(2, "No such file or directory", path)
    return data


def extend_path(path, name): return path
def iter_modules(path=None, prefix=""): return iter(())
def walk_packages(path=None, prefix="", onerror=None): return iter(())
