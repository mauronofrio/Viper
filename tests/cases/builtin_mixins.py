from enum import *
class C(Enum): A = 1
class I(IntEnum): A = 1
print(C._member_type_, C._use_args_, C._new_member_ is object.__new__, I._member_type_, I._use_args_)
print(hash(C.A) == hash("A"), hash(I.A) == 1, I.A == 1, 1 == I.A, {1: 2}.get(I.A), {I.A: 2}.get(1))
class M(type):
    def __setattr__(cls, n, v): print("meta set", n); super().__setattr__(n, v)
    def __delattr__(cls, n): print("meta del", n); super().__delattr__(n)
class X(metaclass=M): pass
X.a = 1; print(X.a); del X.a; print(hasattr(X, "a"))
class Mix:
    def __hash__(self): return 77
    def __eq__(self, o): return "mix"
    def __lt__(self, o): return "mix"
    def __repr__(self): return "mix"
class J(int, Mix): pass
class K(Mix, int): pass
print(hash(J(3)), J(3) == 3, J(3) < 4, repr(J(3)), hash(K(3)), K(3) == 3, K(3) < 4, repr(K(3)))
print(int.__new__ is object.__new__, str.__new__ is object.__new__, "__new__" in int.__dict__, "__new__" in object.__dict__, "__new__" in str.__dict__, "__new__" in tuple.__dict__, "__new__" in type.__dict__)
class AA: pass
print("__new__" in AA.__dict__, AA.__new__ is object.__new__)
class I(int): pass
print(I.__new__ is int.__new__, int.__new__(I, 5) + 1, type(int.__new__(I, 5)).__name__, "__new__" in I.__dict__)
print(int.__repr__ is object.__repr__, I.__repr__ is int.__repr__, "__repr__" in int.__dict__, "__format__" in int.__dict__, "__str__" in int.__dict__, int.__str__ is object.__str__, "__reduce_ex__" in int.__dict__)
print(str.__new__(str, b"ab", "ascii"), float.__new__(float, "2.5"), bytes.__new__(bytes, 3), tuple.__new__(tuple, [1]))
