# Modules that only a call of __import__() names are in the program too.
print(__import__("colorsys").rgb_to_hsv(1, 0, 0), __import__(name="string").digits)
for name in ("sched", "json.decoder", "no_such_module"):
    try:
        m = __import__(name)
        print(m.__name__, hasattr(m, "decoder"))
    except ImportError as e:
        print(type(e).__name__, e, e.name)
print(__import__("json.decoder", fromlist=["JSONDecoder"]).JSONDecoder().decode("[1]"), __import__("xml.dom", globals(), locals(), [], 0).__name__)
