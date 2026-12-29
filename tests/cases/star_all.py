# from m import *: what __all__ says, however it is built
from starpkg import *
import starpkg

print(one, two, four, five, _six, own, later)
for n in ("three", "seven", "unlisted", "a", "os", "shown"):
    print(n, n in globals(), hasattr(starpkg, n))
print(starpkg.a, starpkg.b, starpkg.d, starpkg.e, hasattr(starpkg, "c"), hasattr(starpkg, "_hidden"), sorted(starpkg.__all__))
from token import *
print(NAME, OP, tok_name[STRING], ISEOF(ENDMARKER))
