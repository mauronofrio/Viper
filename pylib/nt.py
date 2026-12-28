"""The system calls of Windows: what `os` offers, plus what only the standard library asks for."""
import _viper


def _getdiskusage(path): return _viper.disk_usage(path)
def _getfinalpathname(path): return _viper.final_path(os.fspath(path))
def _findfirstfile(path): return _viper.find_first(os.fspath(path))
def readlink(path, *, dir_fd=None): return os.readlink(path)          # asked by ntpath while `os` is still loading
def __getattr__(name): return getattr(os, name)


import os       # last: it loads ntpath, which wants the functions above
