import doctest
def f(x):
    """
    >>> f(2)
    3
    >>> f("a")
    Traceback (most recent call last):
    ...
    TypeError: can only concatenate str (not "int") to str
    """
    return x + 1
print(doctest.testmod())
import sys
import tracemalloc
sys.displayhook([1])
sys.displayhook(None)
print(tracemalloc.is_tracing(), tracemalloc.get_traced_memory())
