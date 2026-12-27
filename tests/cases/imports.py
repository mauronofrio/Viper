import modpkg
import modpkg.core as c
from modpkg import Base, hp, VERSION
from modpkg.sub import touch
try:
    import does_not_exist_xyz
except ImportError as e:
    print("missing:", e)
print(modpkg.VERSION, Base().hello(), hp(3), hp(4), c.total, touch(), touch(), modpkg.core.state, __name__)
c.total = 100; print(hp(1), modpkg.sub.touch())
import os.path, sys, time
print(os.path.basename("a/b.txt"), os.path.splitext("x/y.tar.gz"), isinstance(time.time(), float), sys.maxsize)
from math import *
print(floor(2.5), pi)
if __name__ == "__main__": print("main")
