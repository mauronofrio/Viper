def t(f):
    try: print(repr(f()))
    except Exception as e: print("ERR", type(e).__name__, e)
t(lambda: "ab" % "b"); t(lambda: "ab" % 5); t(lambda: "ab" % (1,)); t(lambda: "ab" % ()); t(lambda: "ab" % {}); t(lambda: "ab" % [1]); t(lambda: b"ab" % 1); t(lambda: "%s" % (1, 2)); t(lambda: "%d" % 1); t(lambda: "%s %s" % 1); t(lambda: "ab" % None)
class P:
    def __init_subclass__(cls, **k): print("sub", cls.__name__, k); cls.__init__ = no if cls.__init__ is P.__init__ else cls.__init__
def no(self, *a): raise TypeError("cannot")
class Q(P, z=1): pass
t(lambda: Q())
class M(type): __call__ = dict
class R(metaclass=M): pass
t(lambda: R(a=1))
print(P.__init_subclass__, 1)
