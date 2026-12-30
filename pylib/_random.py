"""The C part of random: the Mersenne Twister of the runtime. The rest is the standard random.py, translated."""
import _mt


class Random:
    def __new__(cls, *args, **kwargs):
        self = object.__new__(cls)
        self._mt = _mt.new()
        return self

    random, getrandbits = _mt.m_random, _mt.m_bits      # they come to the next two with odd arguments

    def _random_(self):
        return _mt.random(self._mt)

    def _getrandbits_(self, k, /):
        return _mt.getrandbits(self._mt, k)

    def seed(self, n=None, /):
        _mt.seed(self._mt, n)

    def getstate(self):
        return _mt.getstate(self._mt)

    def setstate(self, state, /):
        if not isinstance(state, tuple):
            raise TypeError("state vector must be a tuple")
        _mt.setstate(self._mt, state)


_named = lambda r: (r._random_, r._getrandbits_, r._below_)      # what C++ calls by name, or it would be left out
