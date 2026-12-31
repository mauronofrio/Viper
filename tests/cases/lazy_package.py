"""A package that imports its modules when somebody asks for the names in its table."""
import lazypkg
from lazypkg import Leaf, other

print(Leaf.n, other.value, lazypkg.deep_name())
try:
    lazypkg.Absent
except ImportError as e:
    print(e)
try:
    lazypkg.never
except AttributeError as e:
    print(e)
print(lazypkg.first, dir(lazypkg)[:2], lazypkg.__dir__.__annotations__)
print(lazypkg.Listed.n, lazypkg.list.__name__)       # from now on the package's `list` is the module
try:
    dir(lazypkg)
except TypeError as e:
    print(e)
