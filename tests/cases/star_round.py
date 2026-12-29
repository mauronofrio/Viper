# A module that takes every name of the one which imports it later.
from modpkg.round_a import ask
b = ask(); print(b.total, b.inside, b.loop, b.others, b.Kind.__name__, b.system.sep in "\\/", b.ask is ask, hasattr(b, "_hidden"))
