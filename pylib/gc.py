"""The collector of reference cycles is in the runtime (rt_gc.inc)."""
import _viper

DEBUG_STATS, DEBUG_COLLECTABLE, DEBUG_UNCOLLECTABLE, DEBUG_SAVEALL, DEBUG_LEAK = 1, 2, 4, 32, 38
garbage, callbacks = [], []
_state = {"threshold": (2000, 10, 0), "debug": 0}


def enable(): _viper.gc_enable(_state["threshold"][0] > 0)
def disable(): _viper.gc_enable(False)
def isenabled(): return _viper.gc_enabled()


def collect(generation=2):
    if not 0 <= generation <= 2:
        raise ValueError("invalid generation")
    for f in callbacks:
        f("start", {"generation": generation, "collected": 0, "uncollectable": 0})
    n = _viper.gc_collect()
    for f in callbacks:
        f("stop", {"generation": generation, "collected": n, "uncollectable": 0})
    return n


def get_threshold(): return _state["threshold"]


def set_threshold(threshold0, threshold1=10, threshold2=0, /):
    """Only 0, which stops the automatic collection, makes a difference."""
    was = _state["threshold"][0] > 0
    _state["threshold"] = (threshold0, threshold1, threshold2)
    if was != (threshold0 > 0):
        _viper.gc_enable(threshold0 > 0)


def get_count(): return 0, 0, 0
def get_debug(): return _state["debug"]
def set_debug(flags, /): _state["debug"] = flags


def get_stats():
    runs, freed, _ = _viper.gc_stats()
    return [{"collections": 0, "collected": 0, "uncollectable": 0} for _ in range(2)] + [{"collections": runs, "collected": freed, "uncollectable": 0}]


def freeze(): pass
def unfreeze(): pass
def get_freeze_count(): return 0
def is_tracked(obj, /): return not isinstance(obj, (int, float, complex, str, bytes, type(None)))
def is_finalized(obj, /): return _viper.gc_finalized(obj)
def get_objects(generation=None): return _viper.gc_objects()
def get_referrers(*objs): return _viper.gc_referrers(objs)


def get_referents(*objs):
    out = []
    for o in objs:
        if type(o) in (list, tuple):               # numbers are not objects of their own here
            out += reversed(o)
        elif type(o) is dict:
            for pair in o.items():
                out += pair
        else:
            out += _viper.gc_inside(o)
    return out
