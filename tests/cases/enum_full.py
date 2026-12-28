import enum, pickle, copy, json
from enum import *


def attempt(f):
    try:
        return f()
    except Exception as e:
        return type(e).__name__, str(e)


class Color(Enum):
    """doc"""
    _ignore_ = ["junk"]
    junk = [1]
    RED = 1
    GREEN = auto()
    BLUE = "b"
    CRIMSON = 1

    @classmethod
    def _missing_(cls, v): return cls.GREEN if v == "verde" else None

    @nonmember
    class Inner: pass

    tool = nonmember(5)

    @member
    def act(self): return 1

    @property
    def low(self): return self.name.lower()


print([m.name for m in Color], Color("verde"), attempt(lambda: Color(99)), attempt(lambda: Color["X"]), attempt(lambda: Color.X), Color.tool, Color.Inner, Color.RED.low, Color.CRIMSON, len(Color), Color.__members__.keys())
print(attempt(lambda: setattr(Color, "RED", 3)), attempt(lambda: type("Sub", (Color,), {})), attempt(lambda: Color.RED < Color.GREEN), bool(Color), dir(Color.RED)[:3], Color.__doc__, hasattr(Color, "junk"))
try:
    class Dup(Enum): A = 1; A = 2
except TypeError as e:
    print(e)
try:
    @unique
    class U(Enum): A = 1; B = 1
except ValueError as e:
    print(e)
try:
    @verify(CONTINUOUS)
    class V(IntEnum): A = 1; B = 3
except ValueError as e:
    print(e)


class Perm(Flag): R = 4; W = 2; X = 1; RW = R | W
class Loose(Flag, boundary=KEEP): A = 1
class Conf(Flag, boundary=CONFORM): A = 1; B = 2
class IP(IntFlag): A = 1; B = 2


print(Perm.R | Perm.X, Perm(7), ~Perm.R, Perm(0), list(Perm.RW), Perm.R in Perm.RW, attempt(lambda: Perm(8)), Perm.RW ^ Perm.R, bool(Perm(0)), len(Perm.RW), Perm)
print(Loose(9), Conf(7), IP(9), IP.A | 8, IP.A + 1, IP.A | IP.B, repr(~IP.A), Loose.A | Loose(8), Perm.RW.name, Perm(5).name, list(IP), f"{IP.A}", f"{Perm.R}")


class Planet(Enum):
    EARTH = (5.9, 6.3)
    MARS = (0.6, 3.3)

    def __new__(cls, mass, radius):
        o = object.__new__(cls)
        o._value_ = mass
        o.radius = radius
        return o


print(Planet.EARTH.radius, Planet(0.6), Planet.MARS)
Animal = Enum("Animal", "CAT DOG", module=__name__); print(list(Animal), Animal.CAT.value, IntEnum("N", {"a": 3}).a + 1, Enum("Z", ["p", "q"], start=5).q.value)


class Word(StrEnum):


    @staticmethod
    def _generate_next_value_(name, start, count, last): return name.replace("_", "-")
    A_B = auto()


class Num(IntEnum): P = 5; Q = 6
class Both(str, Enum): X = "x"


print(Word.A_B, Word("A-B") is Word.A_B, "A-B" == Word.A_B, Word.A_B.upper(), {Num.P: 1}[5], json.dumps([Num.P, Both.X, {"k": Word.A_B}]), str(Both.X), f"{Both.X}", Both.X == "x", hash(Both.X) == hash("x"), Num.P.bit_length(), max(Num), [10, 20, 30, 40, 50, 60][Num.P])
print(pickle.loads(pickle.dumps(Color.RED)) is Color.RED, copy.deepcopy(Perm.R) is Perm.R, pickle.loads(pickle.dumps(Perm.R | Perm.X)), Color.RED in {Color.RED}, 1 in Color, "zz" in Color, attempt(lambda: 3 in Perm))
print(repr(Color), str(Color.RED), format(Num.P, "04d"), "%d" % Num.P, isinstance(Num.P, int), Num.P.name, Num.P.value, type(Num.P.value).__name__, [m.name for m in reversed(Num)])


@global_enum
class G(Enum): ONE_G = 1


print(G.ONE_G, repr(G.ONE_G), ONE_G is G.ONE_G, enum.show_flag_values(6), enum.bin(5))
match Num.P:
    case Num.Q: print("q")
    case Num.P: print("p")
