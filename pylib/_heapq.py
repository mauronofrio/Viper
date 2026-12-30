"""The functions heapq has in C."""
import _viper


def _check(f, heap, first=" 1"):
    t = type(heap)
    raise TypeError(f"{f}() argument{first} must be list, not {'None' if heap is None else t.__name__ if t.__module__ in ('builtins', '__main__') else t.__module__ + '.' + t.__name__}")


def heappush(heap, item):
    if not isinstance(heap, list):
        _check("heappush", heap)
    _viper.heap_push(heap, item)


def heappop(heap):
    if not isinstance(heap, list):
        _check("heappop", heap, "")
    return _viper.heap_pop(heap, False)


def heapreplace(heap, item):
    if not isinstance(heap, list):
        _check("heapreplace", heap)
    return _viper.heap_replace(heap, item, False)


def heappushpop(heap, item):
    if not isinstance(heap, list):
        _check("heappushpop", heap)
    return _viper.heap_push_pop(heap, item)


def heapify(x):
    if not isinstance(x, list):
        _check("heapify", x, "")
    _viper.heap_make(x, False)


def _heappop_max(heap):
    if not isinstance(heap, list):
        _check("_heappop_max", heap, "")
    return _viper.heap_pop(heap, True)


def _heapreplace_max(heap, item):
    if not isinstance(heap, list):
        _check("_heapreplace_max", heap)
    return _viper.heap_replace(heap, item, True)


def _heapify_max(x):
    if not isinstance(x, list):
        _check("_heapify_max", x, "")
    _viper.heap_make(x, True)


for _f in (heappush, heappop, heapreplace, heappushpop, heapify, _heappop_max, _heapreplace_max, _heapify_max):
    _viper.nobind(_f)
