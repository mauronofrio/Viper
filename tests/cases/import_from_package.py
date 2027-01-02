"""import_module of a relative name made at run time, with the package it starts from; modules whose files are not identifiers (en-GB.py)."""
from modpkg.plug import wire
from tongues.by_tag import near, of

print(wire(1).number, wire(2).__module__)
try:
    wire(3)
except ImportError as e:
    print(e)
print(of("en-GB"), of("pt_BR"), near("it"))
try:
    of("fr-CA")
except ImportError as e:
    print(e)
