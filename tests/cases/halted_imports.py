"""None in sys.modules stops an import, of a module in the program too."""
import sys

sys.modules["colorsys"] = None
sys.modules["modpkg.sub"] = None
try:
    import colorsys
except ImportError as e:
    print(type(e).__name__, e, e.name)
try:
    from colorsys import hls_to_rgb
except ImportError as e:
    print(type(e).__name__, e)
try:
    import modpkg.sub.leaf
except ImportError as e:
    print(type(e).__name__, e)
try:
    from modpkg.sub import leaf
except ImportError as e:
    print(type(e).__name__, e)
try:
    from modpkg import sub
    print(sub)
except ImportError as e:
    print(type(e).__name__, str(e).partition(" (")[0])
del sys.modules["colorsys"], sys.modules["modpkg.sub"]
import colorsys
from modpkg.sub import leaf
print(colorsys.__name__, leaf.value)
