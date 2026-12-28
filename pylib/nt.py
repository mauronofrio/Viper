"""The system calls of Windows: what `os` offers, plus what only the standard library asks for."""
import os
import _viper


def _getdiskusage(path): return _viper.disk_usage(path)
def __getattr__(name): return getattr(os, name)
