# what the functions of os say about something that is not a path, or has a null in it
import datetime
import os

CALLS = {"stat": (), "lstat": (), "access": (1,), "listdir": (), "scandir": (), "remove": (), "unlink": (), "rmdir": (), "mkdir": (), "makedirs": (), "rename": ("q",), "replace": ("q",), "chmod": (1,), "utime": (),
         "symlink": ("q",), "link": ("q",), "truncate": (1,), "readlink": (), "chdir": (), "open": (0,), "fspath": ()}
for x in (2.5, None, datetime.datetime.min, "a\0b", b"a\0b"):
    for name, more in CALLS.items():
        if x is None and name in ("listdir", "scandir"):
            continue
        try:
            getattr(os, name)(x, *more); print(name, "ok")
        except Exception as e:
            print(name, type(e).__name__, e)
for name in ("rename", "replace", "link", "symlink"):
    for x in (2.5, "a\0"):
        try:
            getattr(os, name)("q", x)
        except Exception as e:
            print(name, type(e).__name__, e)
for f in (os.path.getsize, os.path.join, os.path.basename, open):
    for x in (2.5, "a\0b"):
        try:
            print(f(x))
        except Exception as e:
            print(type(e).__name__, e)
