# str() of an instance whose class defines only __repr__
class R:
    def __repr__(self): return "R!"


class S(str, R): pass
class Q(str):
    def __repr__(self): return f"Q({super().__repr__()})"
    def __new__(cls, x=""): return super().__new__(cls, x)
class I(int, R): pass
class J(int):
    def __repr__(self): return "J"
class L(list):
    def __repr__(self): return "L"
class E(Exception):
    def __repr__(self): return "E"
class F(float):
    def __repr__(self): return "F"
class B(bytes):
    def __repr__(self): return "B"
class D(dict, R): pass


q = Q("a"); print(str(q), q, Q(q), repr(Q(q)), f"{q} {q!s} {q!r}", "%s %r" % (q, q), str(R()), [q])
for x in (S("s"), I(3), J(4), L([1]), E("e"), F(2.5), B(b"b"), D(a=1)): print(str(x), repr(x), f"{x}", "%s" % x if not isinstance(x, dict) else "")
print("{} {:>3} {!r}".format(q, q, q), "".join([q, "b"]), str.__str__(q), Q("x").__str__(), str(object=q), print(q) or q.upper())
from modpkg.markup import Markup, escape
m = Markup("<b>"); print(str(m), repr(m), Markup(m), escape("<i>") + m, Markup("%s|") % "<", Markup("").join(["<", m]), f"{m}", m.format())
# str() and repr() give what __str__ and __repr__ return, even if it is of a class derived from str
class H:
    def __str__(self): return m
    def __repr__(self): return m
h = H(); print(type(str(h)).__name__, type(repr(h)).__name__, str(h) is m, type("".join([str(h)])).__name__, type(str(m)).__name__)
class T(str): pass
print(type(T(h)).__name__, T(h) == "<b>", type(str(T("a"))).__name__)
