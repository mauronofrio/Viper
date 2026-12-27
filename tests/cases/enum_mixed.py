from enum import Enum, IntEnum, IntFlag, Flag, auto
from http import HTTPStatus
from collections import namedtuple
print(HTTPStatus(404).phrase, HTTPStatus.OK == 200, repr(HTTPStatus.OK), HTTPStatus.OK, HTTPStatus["NOT_FOUND"].value, HTTPStatus.OK.is_success)
class O(namedtuple("O", "a b")):
    def __new__(cls, x): return super().__new__(cls, x, x + "!")
class P(O, Enum):
    S = "1"
    C = "2"
print(P.S.b, P.S, isinstance(P.S, tuple), P.S.value, P.C.a, len(P))
class Col(Enum):
    R = (1, "r")
    G = (2, "g")
    def __new__(cls, v, l):
        o = object.__new__(cls); o._value_ = v; o.label = l; return o
print(Col.R.value, Col.R.label, Col(2), [c.name for c in Col])
class T(str, Enum):
    A = "a"
    B = "b"
print(T.A == "a", T("b"), T.A.upper(), T.A.value, repr(T.A), {"a": 1}[T.A])
F = IntFlag("F", {"X": 1, "Y": 2, "Z": 4}); print(F.X | F.Z, repr(F.X | F.Z), F(3), int(F.Y), F.X in F(5), ~F.X & 7 == 6, F(8) | 1 == 9)
E = Enum("E", [("one", 1), ("two", 2)]); print(list(E), E.one.name, E("nope") if False else E(2)); print(Enum("Q", "a b").b.value)
class G(Flag):
    A = auto(); B = auto(); C = A | B
print(G.C, G.A | G.B is G.C, G(0), bool(G(0)), repr(G.A), list(G.C))
print({v: k for k, v in F.__members__.items()}[F.X], F.X.__class__.__name__, IntEnum("L", {"a": 5}).a + 1, isinstance(F.X, int))
try: F.X.name = "q"
except AttributeError as e: print("AttributeError")
class H:
    def __init__(self, s): self.s = s
    def __hash__(self): return hash(self.s)
    def __eq__(self, o): return self.s == (o.s if isinstance(o, H) else o)
print({"key": 1}[H("key")], hash(H("key")) == hash("key"))
