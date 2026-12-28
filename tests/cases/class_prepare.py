class Log(dict):
    def __init__(self): super().__init__(); self.order = []

    def __setitem__(self, k, v):
        if k in self and not k.startswith("_"):
            raise TypeError(f"{k!r} already defined")
        if not k.startswith("__"):
            self.order.append(k)
        super().__setitem__(k, v * 2 if type(v) is int else v)


class Named:
    def __set_name__(self, owner, name):
        self.where = owner.__name__, name
        print("set_name", name, hasattr(owner, "marked"))


class Meta(type):
    @classmethod
    def __prepare__(mcs, name, bases, **kw):
        print("prepare", mcs.__name__, name, [b.__name__ for b in bases], kw)
        ns = Log()
        ns["given"] = 1
        return ns

    def __new__(mcs, name, bases, ns, **kw):
        print("new", type(ns).__name__, ns.order, kw)
        cls = super().__new__(mcs, name, bases, dict(ns))
        print("made", name)
        cls.marked = True
        cls.order = ns.order
        return cls

    def __init__(cls, name, bases, ns, **kw):
        print("init", type(ns).__name__, cls.marked)
        super().__init__(name, bases, ns)


class A(metaclass=Meta, option=3):
    x = 1
    y = x + 1            # sees what the mapping stored
    n = Named()

    def f(self): return __class__.__name__, given
    z = [i for i in range(3)]
    del z


given = "global"
print(A.x, A.y, A.given, A.order, A().f(), A.n.where, hasattr(A, "z"))


class B(A):
    def __init_subclass__(cls, **kw): print("sub", cls.__name__, kw, hasattr(cls, "marked")); super().__init_subclass__()
    w = 5


class C(B):
    pass


print(B.w, type(C).__name__, B.order)
try:
    class D(A):
        a = 1
        a = 2
except TypeError as e:
    print(e)


class Plain(type):
    @classmethod
    def __prepare__(mcs, name, bases): return {"extra": name}


class E(metaclass=Plain):
    got = extra


print(E.got, E.extra, Meta.__prepare__("q", ()).order)


class Base:
    def __init_subclass__(cls, tag=None, **kw): cls.tag = tag; super().__init_subclass__(**kw)


class T(Base, tag="t"):
    n = Named()


print(T.tag, type("U", (Base,), {"n": Named()}, tag="u").tag)
