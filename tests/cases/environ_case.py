import os
e = os.environ; e["VipX"] = "1"; print("VipX" in e, e["VipX"], e.get("VipX"), os.getenv("VipX"), e.get("NoSuch"), e.pop("VipX"), "VipX" in e, len(e) == len(dict(e)), type(e.copy()).__name__)
if os.name == "nt": e["vipy"] = "2"; print(e["VIPY"], "VIPY" in list(e), e["Path"] == e["PATH"]); del e["VipY"]
for f in (lambda: e["NoSuch"], lambda: e.__setitem__("A", 1), lambda: e.__delitem__("NoSuch"), lambda: e.pop("NoSuch")):
    try: f()
    except Exception as x: print(type(x).__name__, x)
e.update({"VA": "a"}, VB="b"); print(e["VA"] + e["VB"], e.setdefault("VC", "c"), {**e}["VA"], (e | {"VA": "z"})["VA"], sorted(k for k in e if k in ("VA", "VB", "VC")), isinstance(e, dict), repr(e)[:9])
