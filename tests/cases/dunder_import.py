import sys, importlib
import json, math, os.path
print(__import__("json") is json, __import__("math") is math, __import__("sys") is sys, __import__("os.path") is os, __import__("os.path", None, None, ["join"]) is os.path)
print(importlib.import_module("math") is math, importlib.import_module("sys") is sys)
try: __import__("not_there_at_all")
except ImportError as e: print(type(e).__name__, e, e.name)
import json.decoder
g = {"__package__": "json", "__name__": "json"}
print(__import__("decoder", g, None, ["JSONDecoder"], 1) is json.decoder, __import__("", g, None, ["decoder"], 1) is json, __import__("decoder", {"__name__": "json", "__path__": []}, None, ["x"], 1) is json.decoder)
for a in (("x", {"__package__": ""}, None, (), 1), ("x", {"__package__": "json"}, None, (), 3), ("nope", g, None, ["a"], 1), ("", g), ("x", g, None, (), -1)):
    try: __import__(*a)
    except (ImportError, ValueError) as e: print(type(e).__name__, e)
import http
__import__("http", None, None, ["client"])
print(http.client.HTTPConnection.__name__)
from xml import dom
print(dom.__name__, __file__.replace("\\", "/").split("/")[-1], json.__path__[0].replace("\\", "/").split("/")[-1], json.decoder.__file__.replace("\\", "/").split("/")[-2:])
if "http.client" == "": import http.client, xml.dom
