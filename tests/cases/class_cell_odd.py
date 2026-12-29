# __class__ and super() where they are assigned, deleted, or have nothing to refer to.
class T:
    def tearDown(self):
        nonlocal __class__
        __class__ = T
    def who(self): return __class__
    def pathologies(self):
        class X:
            __class__ = 413
            def f(self): return 1
        x = X(); print(x.__class__, X.__dict__.get("__class__"))
        class X:
            x = __class__
            def f(self): return __class__
        print(X.x is T, X().f() is X)
        class X:
            global __class__
            __class__ = 42
            def f(self): return __class__
        print(globals()["__class__"], X().f() is X, "__class__" in X.__dict__); del globals()["__class__"]
        class X:
            nonlocal __class__
            __class__ = 42
            def f(self): return __class__
        print(__class__, X().f() is X)
t = T(); print(t.who()); t.pathologies(); print(t.who()); t.tearDown(); print(t.who())
class E:
    def f(self):
        nonlocal __class__
        del __class__
        try: super()
        except RuntimeError as e: print(e)
        try: __class__
        except NameError as e: print(str(e)[:60])
E().f()
def t(f, *a):
    try: print(f(*a))
    except Exception as e: print(type(e).__name__, e)
def f(): super()
t(f)
def f(x): super()
t(f, 1)
def f(x): del x; super()
t(f, 1)
def f(*a): super()
t(f, 1)
class C:
    def n(): super()
    def d(x): del x; super()
    def e(x):
        nonlocal __class__
        del __class__
        super()
    def k(self): return super().__init__
    def lam(self): return (lambda: super().__repr__()[:9])()
    def rebind(self): self = 5; return super()
    @classmethod
    def cm(cls): return super().__name__ if 0 else super().__thisclass__
    @staticmethod
    def sm(x): return super().__self__
t(C.n); t(C.d, 1); t(C.k, 5); t(C().lam); t(C().rebind); t(C.cm); t(C.sm, 3); t(C.sm, C); t(C().e)
