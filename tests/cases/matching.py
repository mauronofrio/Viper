from dataclasses import dataclass
@dataclass
class Pt: x: int; y: int
def m(v):
    match v:
        case 0: return "zero"
        case 1 | 2: return "small"
        case int(n) if n > 100: return f"big {n}"
        case int() | float(): return "num"
        case "hi": return "greet"
        case str(s): return "str " + s
        case []: return "empty"
        case [x]: return f"one {x}"
        case [Pt(x=0), *_]: return "origin-ish"
        case [x, *rest, "end"]: return f"{x} {rest} end"
        case (a, b): return f"pair {a} {b}"
        case {"type": "circle", "r": r}: return f"circle {r}"
        case {"k": [a, b], **rest}: return f"k {a} {b} {rest}"
        case Pt(0, y): return f"on y {y}"
        case Pt(x, y) as p: return f"{p} {x} {y}"
        case None | True: return "none/true"
        case _: return "other"
for v in [0, 2, 500, 50, 2.5, "hi", "yo", [], [1], [Pt(0, 1), 2, 3], [1, 2, 3, "end"], (1, 2), {"type": "circle", "r": 3, "z": 1}, {"k": [1, 2], "m": 3}, Pt(0, 5), Pt(1, 2), None, True, {1}]: print(m(v))
