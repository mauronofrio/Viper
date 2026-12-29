# Modules of the standard library that this system does not have.
import dbm, sys
if sys.platform == "win32":
    for f in ("dbm.ndbm", "dbm.gnu"):
        try: print(__import__(f))
        except ImportError as e: print(type(e).__name__, e)
    try: import dbm.ndbm
    except ImportError as e: print(type(e).__name__, e)
    try:
        from dbm import gnu; print(gnu)
    except ImportError as e: print(type(e).__name__, e)
    try:
        from _curses import *
        print("yes")
    except ImportError as e: print(type(e).__name__, e)
import shelve, tempfile, os
with tempfile.TemporaryDirectory() as d:
    with shelve.open(os.path.join(d, "x")) as s: s["a"] = [1, 2]
    with shelve.open(os.path.join(d, "x")) as s: print(dict(s))
print(dbm._defaultmod.__name__)
import xml.dom, xml.sax
print(xml.dom.getDOMImplementation("minidom").createDocument(None, "a", None).toxml(), type(xml.sax.make_parser()).__name__)
