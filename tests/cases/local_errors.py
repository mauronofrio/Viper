"""threading.local: errors for names that are not there."""
import threading


class Mine(threading.local):
    shared = "class"


for o in threading.local(), Mine():
    o.x = 1
    del o.x
    for f in (lambda: o.x), (lambda: delattr(o, "x")), (lambda: delattr(o, "shared")), (lambda: setattr(o, "__dict__", {})), (lambda: delattr(o, "__dict__")):
        try:
            print(f())
        except AttributeError as e:
            print(e, "|", e.name, type(e.obj).__name__)
