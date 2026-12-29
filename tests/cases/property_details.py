# property: documentation, names, errors, subclasses; enumerate and reversed: arguments and subclasses.
import pickle, copy
def t(f, *a, **k):
    try: print(repr(f(*a, **k)).split(" at 0x")[0])
    except Exception as e: print(type(e).__name__, e)
class C:
    foo = property()
    bar = property(lambda s: 1, doc="d")
    def _g(s): "doc g"; return 5
    baz = property(_g)
c = C()
for n in "foo", "bar", "baz":
    t(getattr, c, n); t(setattr, c, n, 1); t(delattr, c, n)
print(C.foo.__name__ if hasattr(C.foo, "__name__") else "-", C.baz.__name__, C.bar.__doc__, C.baz.__doc__, C.foo.__doc__)
class N: x = C.__dict__["foo"]
p = property(None); 
class M: pass
M.y = p; t(lambda: M().y); t(setattr, M(), "y", 1); t(delattr, M(), "y")
q = property(lambda s: 1); q.__name__ = "oof"; print(q.__name__); M.z = q; t(setattr, M(), "z", 1); del q.__name__; print(q.__name__ if hasattr(q, "__name__") else "none")
t(property().__set_name__); t(property().__set_name__, 1); t(property().__set_name__, 1, 2, 3); r = property(); r.__set_name__(M, "nm"); print(r.__name__); r.__doc__ = "new"; print(r.__doc__)
class S(property): "sub doc"
class S2(property): pass
def g(self): "user"; return 1
print(S(g).__doc__, S(g, doc="x").__doc__, S2(g).__doc__, S(lambda s: 1).__doc__, S2(lambda s: 1).__doc__, S().__doc__, property(g).getter(lambda s: 2).__doc__, S2(g).getter(lambda s: 2).__doc__, S2(g, doc="z").getter(g).__doc__)
class S3(property): __slots__ = ("foo",)
def h(self): return 1
t(S3, g); s = S3(h, doc="x"); s.foo = 5; print(s.foo); t(lambda: s.__doc__)
class S4(property):
    def __init__(s, *a, **k): super().__init__(*a, **k); s.extra = 1
class U:
    @S4
    def v(self): "vdoc"; return 7
    @v.setter
    def v(self, x): self.w = x
u = U(); u.v = 3; print(u.v, u.w, type(U.v).__name__, U.v.extra, U.v.__doc__)
t(property, 1, 2, 3, 4, 5); t(property, fgett=1); t(lambda: property(fget=g, doc="k").__doc__); t(lambda: setattr(property(g), "fget", 1)); t(lambda: property(g).nope)
print(property(g).__isabstractmethod__, property.__get__(property(g), None, int).__class__.__name__, property(g).__get__(5), sorted(x for x in dir(property) if not x.startswith("__")))

t(property.__get__, property(g), None); t(property.__get__, property(g), 5)
t(enumerate); t(enumerate, "ab", 1, 2); t(lambda: list(enumerate(iterable="ab"))); t(lambda: list(enumerate(iterable="ab", start=2))); t(lambda: list(enumerate(start=2, iterable="ab"))); t(lambda: list(enumerate("ab", start=2)))
t(enumerate, "ab", iterable="c"); t(enumerate, start=1); t(enumerate, "ab", stop=1); t(enumerate, "ab", 1.5); t(enumerate, 5); t(enumerate, "ab", 3, 4); t(enumerate, "a", 1, start=2)
class En(enumerate): pass
e = En("abc", 2 ** 63 - 1); print(type(e).__name__, next(e), next(e), list(e)); e = En("abc"); print(list(pickle.loads(pickle.dumps(enumerate("abc", 5)))), list(copy.copy(enumerate("abc")))); next(e); r = e.__reduce__(); print(r[0], list(r[1][0]), r[1][1:])
t(reversed); t(reversed, "a", "b"); t(reversed, 5); t(reversed, {1}); t(reversed, "abc", x=1); t(reversed, iter("a"))
class R1:
    __reversed__ = None
    def __len__(s): return 1
    def __getitem__(s, i): return 1
class R2:
    def __len__(s): return 3
    def __getitem__(s, i): return i
class R3:
    def __reversed__(s): return "own"
class Rv(reversed): pass
t(reversed, R1()); t(lambda: list(reversed(R2()))); t(reversed, R3()); r = Rv("abc"); print(type(r).__name__, next(r), r.__length_hint__(), list(r)); r = reversed("abc"); next(r); print(r.__reduce__()[1:], list(pickle.loads(pickle.dumps(r)))); r.__setstate__(0); print(list(r))
