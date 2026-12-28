"""Viper frees objects as soon as nothing refers to them; it has no collector for reference cycles, so there is nothing to collect."""
DEBUG_STATS, DEBUG_COLLECTABLE, DEBUG_UNCOLLECTABLE, DEBUG_SAVEALL, DEBUG_LEAK = 1, 2, 4, 32, 38
garbage, callbacks = [], []
_state = {"on": True, "threshold": (2000, 10, 0), "debug": 0}


def enable(): _state["on"] = True
def disable(): _state["on"] = False
def isenabled(): return _state["on"]


def collect(generation=2):
    if not 0 <= generation <= 2:
        raise ValueError("invalid generation")
    return 0


def get_threshold(): return _state["threshold"]
def set_threshold(threshold0, threshold1=10, threshold2=0, /): _state["threshold"] = (threshold0, threshold1, threshold2)
def get_count(): return 0, 0, 0
def get_debug(): return _state["debug"]
def set_debug(flags, /): _state["debug"] = flags
def get_stats(): return [{"collections": 0, "collected": 0, "uncollectable": 0} for _ in range(3)]
def freeze(): pass
def unfreeze(): pass
def get_freeze_count(): return 0
def is_tracked(obj, /): return not isinstance(obj, (int, float, complex, str, bytes, type(None)))
def is_finalized(obj, /): return False
def get_objects(generation=None): raise NotImplementedError("gc.get_objects() is not supported by Viper")
def get_referrers(*objs): raise NotImplementedError("gc.get_referrers() is not supported by Viper")
def get_referents(*objs): raise NotImplementedError("gc.get_referents() is not supported by Viper")
