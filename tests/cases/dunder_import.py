import sys, importlib
import json, math, os.path
print(__import__("json") is json, __import__("math") is math, __import__("sys") is sys, __import__("os.path") is os, __import__("os.path", None, None, ["join"]) is os.path)
print(importlib.import_module("math") is math, importlib.import_module("sys") is sys)
try: __import__("not_there_at_all")
except ImportError as e: print(type(e).__name__, e, e.name)
