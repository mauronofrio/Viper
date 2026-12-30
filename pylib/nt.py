"""The system calls of Windows: what `os` offers, plus what only the standard library asks for."""
import _viper


def _getdiskusage(path): return _viper.disk_usage(path)
def _getfinalpathname(path): return _alike(_viper.final_path(path), path)
def _findfirstfile(path): return _alike(_viper.find_first(path), path)
def _alike(text, path): return os.fsencode(text) if isinstance(os.fspath(path), bytes) else text
def _path_isjunction(path):
    try:
        return os.lstat(path).st_reparse_tag == 0xA0000003      # IO_REPARSE_TAG_MOUNT_POINT
    except (OSError, ValueError):
        return False


def readlink(path, *, dir_fd=None): return os.readlink(path)          # asked by ntpath while `os` is still loading
def _getfullpathname(path):
    path = path.__fspath__() if hasattr(path, "__fspath__") else path
    return _viper.full_path(path.decode()).encode() if isinstance(path, bytes) else _viper.full_path(path)


_LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR, _LOAD_LIBRARY_SEARCH_DEFAULT_DIRS = 0x100, 0x1000
def __getattr__(name):
    if "os" not in globals():                         # asked by ntpath while `os` is still loading
        raise AttributeError(f"module 'nt' has no attribute {name!r}")
    return getattr(os, name)


import os       # last: it loads ntpath, which wants the functions above
