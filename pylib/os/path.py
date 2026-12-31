import sys

if sys.platform == "win32":
    from ntpath import *
    __name__ = "ntpath"
else:
    from posixpath import *
    __name__ = "posixpath"
