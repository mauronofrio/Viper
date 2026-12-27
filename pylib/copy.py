class Error(Exception):
    pass


def copy(x):
    if hasattr(type(x), "__copy__"):
        return x.__copy__()
    if isinstance(x, (list, dict, set)) and type(x) in (list, dict, set):
        return x.copy()
    if not hasattr(x, "__dict__") or callable(x) or isinstance(x, type):
        return x
    return _rebuild(x, lambda v: v)


def _rebuild(x, conv):
    if isinstance(x, tuple):
        return type(x)(*[conv(v) for v in x]) if hasattr(x, "_fields") else x
    r = object.__new__(type(x), *(x.args if isinstance(x, BaseException) else ()))
    if isinstance(x, list):
        for v in x:
            r.append(conv(v))
    elif isinstance(x, dict):
        for k, v in x.items():
            r[k] = conv(v)
    elif isinstance(x, set):
        for v in x:
            r.add(v)
    for k, v in x.__dict__.items():
        object.__setattr__(r, k, conv(v))
    return r


def deepcopy(x, memo=None):
    if x is None or isinstance(x, (int, float, str, bytes, type, range)) or type(x) in (bool,):
        return x
    if memo is None:
        memo = {}
    if id(x) in memo:
        return memo[id(x)]
    if hasattr(type(x), "__deepcopy__"):
        r = x.__deepcopy__(memo)
    elif type(x) is list:
        r = memo[id(x)] = []
        for v in x:
            r.append(deepcopy(v, memo))
    elif type(x) is dict:
        r = memo[id(x)] = {}
        for k, v in x.items():
            r[deepcopy(k, memo)] = deepcopy(v, memo)
    elif type(x) is tuple:
        r = tuple([deepcopy(v, memo) for v in x])
    elif type(x) in (set, frozenset):
        r = type(x)([deepcopy(v, memo) for v in x])
    elif callable(x) or not hasattr(x, "__dict__"):
        return x
    elif isinstance(x, (list, dict, set, tuple, BaseException)):
        r = _rebuild(x, lambda v: deepcopy(v, memo))
    else:
        r = memo[id(x)] = object.__new__(type(x))
        for k, v in x.__dict__.items():
            object.__setattr__(r, k, deepcopy(v, memo))
    memo[id(x)] = r
    return r


def replace(obj, /, **changes):
    f = getattr(obj, "__replace__", None) or getattr(obj, "_replace", None)
    if f is not None:
        return f(**changes)
    import dataclasses
    return dataclasses.replace(obj, **changes)


class Error(Exception): pass


error = Error
