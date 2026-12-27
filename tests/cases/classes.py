class Animal:
    count = 0
    def __init__(self, name): self.name = name; Animal.count += 1
    def speak(self): return "..."
    def __repr__(self): return f"{type(self).__name__}({self.name!r})"
    def __eq__(self, o): return isinstance(o, Animal) and self.name == o.name
    def __hash__(self): return hash(self.name)
    def __lt__(self, o): return self.name < o.name
class Dog(Animal):
    def __init__(self, name, age=1): super().__init__(name); self.age = age
    def speak(self): return "Woof " + super().speak()
    @property
    def years(self): return self.age * 7
    @years.setter
    def years(self, v):
        if v < 0: raise ValueError("neg")
        self.age = v // 7
    @staticmethod
    def make(): return Dog("made")
    @classmethod
    def create(cls, n): return cls(n, 3)
d = Dog("rex"); print(d, d.speak(), d.years, Dog.make(), Dog.create("x").age, Animal.count)
d.years = 21; print(d.age)
try: d.years = -1
except ValueError as e: print("err", e)
print(d == Dog("rex"), d != Animal("zed"), len({d, Dog("rex")}), sorted([Dog("z"), Dog("b")]))
print(isinstance(d, Animal), issubclass(Dog, Animal), type(d) is Dog, Dog.__mro__[1].__name__, Dog.__bases__)
print(hasattr(d, "age"), getattr(d, "nope", 5), d.__dict__, vars(d) == d.__dict__)
setattr(d, "dyn", 1); print(d.dyn); del d.dyn; print(hasattr(d, "dyn"))
try: d.missing
except AttributeError as e: print(e)
class Vec:
    def __init__(s, x, y): s.x, s.y = x, y
    def __add__(s, o): return Vec(s.x + o.x, s.y + o.y)
    def __mul__(s, k): return Vec(s.x * k, s.y * k)
    __rmul__ = __mul__
    def __neg__(s): return Vec(-s.x, -s.y)
    def __abs__(s): return (s.x ** 2 + s.y ** 2) ** 0.5
    def __iter__(s): yield s.x; yield s.y
    def __getitem__(s, i): return (s.x, s.y)[i]
    def __len__(s): return 2
    def __bool__(s): return bool(s.x or s.y)
    def __contains__(s, v): return v in (s.x, s.y)
    def __call__(s, k): return s * k
    def __str__(s): return f"<{s.x}, {s.y}>"
    def __format__(s, spec): return "V" + spec
    def __iadd__(s, o): s.x += o.x; s.y += o.y; return s
v = Vec(3, 4); w = v; v += Vec(1, 1); print(w is v, str(v), 2 * v, v * 2, -v, abs(Vec(3, 4)), list(v), v[1], len(v), bool(Vec(0, 0)), 4 in v, v(3), f"{v:abc}", [*v])
try: v + 1
except AttributeError as e: print(e)
try: v - v
except TypeError as e: print(e)
class A:
    def who(self): return "A"
class B(A):
    def who(self): return "B" + super().who()
class C(A):
    def who(self): return "C" + super().who()
class D(B, C):
    def who(self): return "D" + super().who()
print(D().who(), [c.__name__ for c in D.__mro__])
class Dyn:
    def __getattr__(self, n): return "dyn_" + n
    def __setattr__(self, n, v): object.__setattr__(self, n, v * 2)
y = Dyn(); y.a = 4; print(y.a, y.zzz)
class P:
    __secret = 1
    def get(self): return self.__secret
print(P().get(), P._P__secret)
class Ctx:
    def __enter__(self): print("in"); return self
    def __exit__(self, t, v, tb): print("out", t.__name__ if t else None, v); return t is KeyError
with Ctx() as c: print("body")
with Ctx(), Ctx(): raise KeyError("k")
def early():
    with Ctx(): return "ret"
print(early())
class L(list):
    def total(self): return sum(self)
    def append(self, x): super().append(x * 10)
l = L([1, 2]); l.append(3); print(l, l.total(), len(l), isinstance(l, list), l[0:2], l + [1])
class Dd(dict):
    def __missing__(self, k): return k * 2
    def __setitem__(self, k, v): super().__setitem__(k, v + 1)
z = Dd(a=1); z["b"] = 1; print(z, z["q"], "q" in z, z.get("q"))
class Meta(type):
    def __new__(m, n, b, ns): ns["tag"] = n.lower(); return super().__new__(m, n, b, ns)
    def __len__(cls): return 42
class M(metaclass=Meta): pass
print(M.tag, len(M), type(M).__name__)
class Reg:
    subs = []
    def __init_subclass__(cls, **k): super().__init_subclass__(); cls.subs.append((cls.__name__, k))
class R1(Reg, key=1): pass
print(Reg.subs)
class Desc:
    def __set_name__(s, o, n): s.n = "_" + n
    def __get__(s, o, t=None): return getattr(o, s.n, "unset")
    def __set__(s, o, v): setattr(o, s.n, v + 1)
class UD: f = Desc()
u = UD(); print(u.f); u.f = 1; print(u.f, u.__dict__)
class Outer:
    class Inner:
        val = 3
    k = [i for i in range(3)]
print(Outer.Inner().val, Outer.k)
class Single:
    inst = None
    def __new__(cls, *a):
        if cls.inst is None: cls.inst = super().__new__(cls)
        return cls.inst
print(Single() is Single())
class Rec:
    def __del__(self): print("del")
r = Rec(); r = None; print("after")
class Bag:
    def __init__(self, **k): self.__dict__.update(k)
bg = Bag(a=1, b=2); dd = bg.__dict__; bg.c = 3; dd["e"] = 5; del dd["a"]; del bg.b
print(dd, bg.e, hasattr(bg, "a"), vars(bg) is dd, sorted(x for x in dir(bg) if x[0] != "_")); bg.__dict__ = {"z": 1}; print(bg.z, hasattr(bg, "c"))
def fa(): pass
fa.__dict__["k"] = 1; fa.j = 2; print(fa.k, fa.__dict__)
