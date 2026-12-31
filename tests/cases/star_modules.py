"""`from package import *` imports the modules that its __all__ names."""
import sys
from starmods.listed import *

print(sorted(x for x in globals() if x.startswith("m_")), m_one.value, plain)
print(sorted(x for x in sys.modules if x.startswith("starmods.listed")))


def later():
    from starmods import user
    return user.names


print(later())
