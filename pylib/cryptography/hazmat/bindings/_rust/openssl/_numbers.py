"""The numbers that make a key: classes with fields that only read, compared by them."""
from cryptography.hazmat.bindings._rust._args import exact


class Numbers:
    __slots__ = ("_v",)
    _names = ()

    def __eq__(self, other): return self._v == other._v if type(other) is type(self) else NotImplemented

    __hash__ = None


def field(i): return property(lambda self: self._v[i])


def ints(**values):
    for name, x in values.items():
        exact(x, name, int)
    return tuple(values.values())
