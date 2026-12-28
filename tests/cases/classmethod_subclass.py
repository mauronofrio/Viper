# classes derived from classmethod and staticmethod
import functools
class classonly(classmethod):
    def __get__(self, instance, cls=None):
        if instance is not None: raise AttributeError("only on the class")
        return super().__get__(instance, cls)
class tagged(staticmethod):
    def __init__(self, f): super().__init__(f); self.tag = f.__name__.upper()
class A:
    n = 3
    @classonly
    def make(cls, k=1): return cls.__name__, cls.n * k
    @tagged
    def st(x): return x + 1
    @classmethod
    def plain(cls): return cls.__name__
class B(A): n = 5
print(A.make(), B.make(2), A.st(1), A().st(2), A.__dict__["st"].tag, type(A.__dict__["make"]).__name__, isinstance(A.__dict__["make"], classmethod))
try: A().make()
except AttributeError as e: print(e)
print(classmethod(lambda c: c.__name__).__get__(None, B)(), classmethod(lambda c: c).__get__(B())() is B, staticmethod(len).__get__(None, B)("ab"), A.__dict__["make"].__func__.__name__, A.__dict__["make"].__wrapped__.__name__)
print(super(B, B).plain(), super(B, B()).plain(), tagged(len)("abc"), callable(tagged(len)))
# functions written in C are not methods, wherever their module comes from
import hashlib, os, time, zlib, json
class H: digest = hashlib.sha256; md = hashlib.md5; crc = zlib.crc32; join = os.path.join; pid = os.getpid
print(H().digest().name, H().md(b"a").hexdigest(), H().crc(b"a"), H.digest is hashlib.sha256, isinstance(H().pid(), int))
try: print(H().join("a"))
except TypeError as e: print("a method")
