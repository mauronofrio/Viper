# The names in __slots__ are attributes of the class: descriptors that read, write and delete the value of an instance.
import copy, pickle, types
def show(label, f, *a):
    try: r = f(*a)
    except Exception as e: print(label, type(e).__name__, e)
    else: print(label, r)
class A:
    __slots__ = ("x", "_y", "__z")
    k = 1
    def __init__(self, x=0): self.x = x
class B(A):
    __slots__ = ("w",)
class C(A): pass
class D(A):
    __slots__ = {"doc": "what it is"}
a, b, c = A(5), B(6), C(7)
m = A.x
print(m, type(m), type(m) is types.MemberDescriptorType, m is A.x, B.x is m, C.x is m, B.w, A._y, A._A__z)
print(m.__name__, m.__qualname__, m.__objclass__ is A, m.__doc__, D.doc.__doc__, hasattr(m, "__get__"), hasattr(m, "__set__"), hasattr(m, "__delete__"), callable(m))
print(m.__get__(a), m.__get__(a, A), m.__get__(b), m.__get__(None, A) is m, m.__set__(b, 9), b.x, m.__delete__(b), hasattr(b, "x"))
show("unset", m.__get__, b); show("unset", lambda: b.x); show("other", m.__get__, 5); show("other", m.__set__, 5, 1); show("other", B.w.__get__, a); show("none", m.__get__, None); show("none", m.__get__, None, None); show("del", m.__delete__, b); show("many", m.__get__); show("many", m.__set__, a)
print(sorted(k for k in vars(A) if k not in ("__firstlineno__", "__static_attributes__", "__weakref__")), sorted(k for k in dir(A) if not k.startswith("__")), sorted(k for k in dir(a) if not k.startswith("__")))
print("x" in vars(A), "x" in vars(B), vars(A)["x"] is m, vars(B)["w"] is B.w, {k: type(v).__name__ for k, v in vars(A).items() if k in ("x", "k", "_A__z")}, A.__dict__.get("x") is m, A.__slots__, D.__slots__)
print(getattr(A, "x") is m, hasattr(A, "x"), hasattr(A, "nope"), getattr(A, "q", None), [getattr(v, "__name__", None) for v in (A.x, B.w)])
def write(): A.x = 5
class E(A): __slots__ = ("x",)
e = E(1); print(E.x is A.x, E.x.__objclass__ is E, A.x.__get__(e, E) if False else "", e.x)
print(repr(copy.copy(a).x), pickle.loads(pickle.dumps(a)).x)
class F: __slots__ = ("a", "b")
class G(F):
    a = property(lambda self: "prop")
print(G().a, type(G.a).__name__, type(F.a).__name__, F.a.__get__(G()) if False else "")
F.a = 3; print(F.a, F().a)
def late(): F().a = 1
show("late", late)
del F.a; show("gone", lambda: F.a); show("gone", lambda: F().a); show("set", late)
with_doc = type("T", (), {"__slots__": ["v"]}); t = with_doc(); t.v = 1; print(with_doc.v, t.v)
import inspect
print(inspect.ismemberdescriptor(A.x), inspect.isdatadescriptor(A.x), inspect.isroutine(A.x), inspect.getattr_static(a, "x") is A.x, inspect.ismethoddescriptor(A.x))
