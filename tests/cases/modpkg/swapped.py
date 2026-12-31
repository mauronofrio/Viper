"""Puts an object in its own place, as twisted.internet.reactor does."""
import sys

del sys.modules["modpkg.swapped"]


class Reactor:
    def answer(self): return "from the object"


import modpkg
modpkg.swapped = sys.modules["modpkg.swapped"] = Reactor()
