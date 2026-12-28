# folders without __init__.py are packages too
import nspkg.inner
from nspkg.deep.leaf import X
from nspkg import inner
import nspkg.deep as d

print(nspkg.inner.where(), X, inner is nspkg.inner, nspkg.__name__, d.leaf.X)
print(getattr(nspkg, "__file__", None), len(list(nspkg.__path__)))
try:
    from nspkg import nothing
except ImportError as e:
    print(type(e).__name__, str(e).split(" (")[0])
