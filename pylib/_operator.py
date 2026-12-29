import _viper
from operator import *


def _compare_digest(a, b, /):
    """Compares in a time that does not tell where the difference is."""
    if isinstance(a, str) and isinstance(b, str):
        if not (a.isascii() and b.isascii()):
            raise TypeError("comparing strings with non-ASCII characters is not supported")
        a, b = a.encode(), b.encode()
    elif isinstance(a, str) or isinstance(b, str):
        raise TypeError("unsupported operand types(s) or combination of types: '%s' and '%s'" % (type(a).__name__, type(b).__name__))
    a, b = _viper.buffer(a), _viper.buffer(b)
    r = len(a) ^ len(b)
    for x, y in zip(a, b):
        r |= x ^ y
    return r == 0


_compare_digest.__name__ = _compare_digest.__qualname__ = "compare_digest"
