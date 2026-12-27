import json
d = {"a": [1, 2.5, None, True, "è\n\"q\"\\"], "b": {"c": {}, "d": []}, "e": -1e30, "f": 1e16, "g": 0.1, 3: "k", None: 1, "emoji": "😀"}
print(json.dumps(d)); print(json.dumps(d, indent=2, ensure_ascii=False)); print(json.dumps({"b": 1, "a": (1, 2)}, sort_keys=True, separators=(",", ":")))
s = '{"x": [1, -2, 3.5e3, true, false, null, "\\u00e8\\n\\ud83d\\ude00 \\/"], "y": {"z": {}}, "n": 123456789012345678901234567890}'
o = json.loads(s); print(o, type(o["x"][2]).__name__); print(json.loads(json.dumps(o)) == o, json.loads(" [ ] "), json.loads('"a"'), json.loads("0"), json.loads(b"[1]"))
for bad in ["", "{", "[1,]", '{"a" 1}', '{"a":1,}', "[1 2]", "nul", '"abc', "1 2", '{a:1}', '"\\x"', "01"]:
    try: print(json.loads(bad))
    except json.JSONDecodeError as e: print(repr(bad), e)
class E(json.JSONEncoder):
    def default(self, o): return list(o) if isinstance(o, set) else super().default(o)
print(json.dumps({1, }, cls=E), json.dumps(object, default=lambda o: "obj"), json.loads('{"a": 1}', object_hook=lambda d: list(d.items())))
try: json.dumps({"s": {1}})
except TypeError as e: print(e)
