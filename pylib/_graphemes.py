"""Texts divided into graphemes, what a reader calls a letter: an e with its accent, a flag, a family of emoji. The rules are those of UAX #29."""
from bisect import bisect_right

# Written by tools/grapheme_tables.py: for each range, how far it is from the end of the one before, its kind, how many more it has
TABLE = (
    "0O1f,5fO20,9X,3O,0X,251M6f,113M6,107M2c,1M,1M1,1M1,1M,38P5,aMa,1O,2eM14,10M,65M6,0P,1M5,2M1,1M3,21P,1M,1eM1a,5bMa,3aM8,9M,18M3,1M8,1M2,1M4,2bM2,34P1,5"
    "M8,2aM17,0P,0M1f,0S,11I24,0M,0S,0M,1S2,0M7,0S3,0K,0S1,1M6,0I7,2M1,14I7,1M,0S1,11I13,1I6,1I,3I3,2M,1M,0S1,0M3,2S1,2S1,0K,9M,4I1,1I,2M1,cI1,cM,2M1,0S,38"
    "M,1S2,0M1,4M1,2M2,3M,1eM1,3M,bM1,0S,11I13,1I6,1I1,1I4,2M,1S2,0M4,1M1,0S,1S1,0K,14M1,15I,0M5,1M,0S1,11I13,1I6,1I1,1I4,2M,1M1,0S,0M3,2S1,2S1,0K,7M2,4I1,"
    "1I,2M1,dI,10M,3bM,0S,0M,0S1,3S2,1S2,0M,9M,28M,0S2,0M,10I13,1If,2M,1M2,0S3,1M2,1M2,0K,7M1,1I2,7M1,1dM,0S1,38M,1S,0M1,0S,0M,0S1,1M2,1M3,7M1,bM1,fS,cM1,0"
    "S1,11I25,0M1,1M,0S1,0M3,1S2,1S2,0K,0P,8M,aM1,1dM,0S1,46M,4M,0S1,0M2,1M,1S6,0M,12S1,3dM,1S,0M6,cM7,62M,1S,0M8,bM6,49M1,1bM,1M,1M,4S1,31Md,0S,0M4,1M1,5M"
    "a,1M23,9M,39I2a,2M3,0S,0M5,1K,0M,0S1,0M1,0I,10I5,0S1,0M1,0I3,0M2,0I,3I1,7I2,0M3,0Ic,0M,1S,0M1,6M,0I,eM,62L5f,0V47,0T57,15dM2,3b2M3,1cM2,1dM1,1eM1,cI33"
    ",0M1,0S,0M6,0S7,0M,0S1,0M8,0K,0M,9M,2dM2,0O,0M,75M1,22M,76M2,0S3,0M1,0S2,4S1,0M,0S5,0M2,dbM1,0S1,0M,4I34,0S,0M,0S,0M6,1K,1M,2M7,0S5,0M9,2M,30M2d,2Mb,1"
    "4M3,0S,6I1,6I20,0M9,0S3,0M1,0K,0I7,1eM8,cM1,0S,0I1d,0S,0M3,0S1,0M2,0K,0M1,0I1,bI2,28M,0S,0M1,0S2,0M,0S,0M4,30S7,0M7,0S1,0M1,98M2,1Mc,0S,0M6,4M,6M,2S,0"
    "M1,c6M3f,20bO,0N,0Z,0O1,18O6,dX,cX,16Of,60M20,31X,16X,5aX5,fX1,16fX1,cX,a6X,19Xa,4X2,c7X,e7X1,aX,9X,3aX3,1X4,9X,2X,2X1,2X,4X,2X,1X1,2X,3X,3X1,8X2,5X,1"
    "X,5Xb,bX1,2X,1X1,1X,12X,2X1,12X5,1X,1X1,3X1,5X,2X1,4X1,bX1,5X1,2X,5X1,1X,1X1,14X1,5X5,1X3,2X,4X,2X,2X5,1X,2X,1X,1X,6X,3X,6X,aX1,fX,2X,4X,1X,4X2,1X,bX1"
    ",30X2,9X,eX,eX,174X1,1cfX2,13X1,33X,4X,199M2,8dM,60M1f,22aM5,0X,cX,5bM1,1fcX,1X,73d5M3,1M9,20M1,50M1,110M,3M,4M,17S1,0M1,0S,4M,53S1,32Sf,0M1,1aM11,dM,"
    "26M7,19Ma,0S,0M,cL1c,3M2,0S,5I2,3I23,0M,0S1,0M3,0S1,0M1,0S1,0K,1fI4,0M,1I8,aI4,2aM5,0S1,0M1,0S1,0M1,cM,8M,0S,12If,1I2,6I,1M,1I1,30M,1M2,2M1,5M1,1M,1eI"
    "a,0S,0M1,0S1,5S,0K,c9I1a,8S1,0M,0S1,0M,0S1,1S,0M,2bc2V16,4T30,2322M,2e1Mf,10Mf,cfO,9eM1,50Ob,201M,e2M,95M4,685I,0M2,1M1,5M3,0I3,1I2,1I1c,2M2,4K,a5M1,2"
    "3dM3,41M4,13dM1,4dM5,46Ma,31M3,7aS,0M,0S,35Me,29M,2M1,aM2,0S,2dS2,0M3,0S1,0M1,2P,4M,aP,32M2,0I23,0M4,0S,0M5,0K,0M,fI,0S1,0I,2bM,cM1,0S,30S2,0M8,0S,0M,"
    "1P1,5M3,1S,0M,5cS2,0M2,0S1,0M3,6M,2M,9dM,0S2,0M7,15M1,0S1,37M1,1M,0S,0M,0S3,2S1,2S1,0M,9M,aS1,2M6,3M4,bI9,1I,2I,1I25,2M,0S1,0M5,1M,2M,1M2,0S,1S1,0M1,0"
    "K,0P,0M,eM1,52S2,0M7,0S1,0M2,0S,0M,17M,51M,0S1,0M5,0S,0M,0S1,0M,0S,0M1,0S,0M1,ebM,0S1,0M3,2S3,0M1,0S,0M1,1bM1,52S2,0M7,0S1,0M,0S,0M1,6aM,0S,0M,0S1,0M7"
    ",65M,0S,0M,2M3,0S,0M4,100S2,0M8,0S,0M1,c5I6,2I,2I7,1I1,1I17,0M,0S4,1S1,2M2,0K,0P,0S,0P,0S,0M,8dS2,0M3,2M1,0S3,0M,3S,1bI,0M9,0I27,0M5,0S,1M3,8K,8I,0M5,"
    "0S1,0M2,0I27,0P5,0Mc,0S,0M,0K,c6M,0S,0M2,0S,0M,0S,c7S,0M6,1M5,0S,0M,52M15,1S,0M6,0S,0M1,0S,0M1,7aM5,3M,1M1,1M6,0P,0M,42S4,1M1,1S1,0M,0S,0M,15bM1,0S1,9"
    "M1,0P,0S,0Ic,1I21,0S1,0M4,3S1,0M1,0K,17M,14d5Of,0M,6Me,2cc8Mb,0S2,0M2,9c0M4,3bM6,22cV,3V3,1e4M,1S36,7M3,51M,bM1,4cabM1,1O3,125cM2d,2M16,21eM4,3M5,0O7,"
    "0M7,2M6,1eM3,94M2,7bbM36,4M31,8M,eM,16M4,1Me,550M6,1M10,2M6,1M1,1M4,64M,a0M6,177M,3dM3,1fcM3,feM1,f3M,2M,7M1,5M,1daM6,6dM6,6b9X,27X3,64Xb,fX1,fX,eX1,2"
    "5X9,70X1,cX1,eX,2X9,13X37,0R19,1Xe,aX,14X,2X8,1X3,9X16,6Xbb,2X6f,2X1,1X2,2X52,2X2,1X3,0M4,0Xfd,1X3e,bX5,1X17,7X1,2X7,cX,2X3,2X,4X1,dX1,2X,8X1,9X,5X2,c"
    "X2,8X2,2X,1X,4X,6X,3X,6X55,30X45,5X7,2X10,3X,1X5,2Xc,daX25,cX3,38X7,aX5,28X7,1eX1,cX3,2Xd,9X26,cX2e,1X9,1Xb8,58X7,eX91,100X3fd,c0002O1f,0M5f,0O7f,0Mef"
    ",0Oe0f"
)
# In the same form: what Unicode calls alphabetic and is not a letter for str.isalpha
LETTERS = (
    "363Yc,240Yd,1Y,1Y1,1Y1,1Y,48Ya,30Yc,1Y6,10Y,65Y6,4Y3,2Y1,4Y,23Y,1eYf,66Ya,65Y1,3Y8,1Y2,1Y3,62Y,7Y,3cYb,3Y6,6Y13,36Y1,2Ye,1Y1,5Y2,aY1,1dY2,3aY6,2Y1,2Y1"
    ",aY,aY1,1dY2,3aY4,4Y1,2Y1,4Y,1eY1,3Y,bY2,3aY7,1Y2,1Y1,15Y1,16Y2,4Y2,3aY6,2Y1,2Y1,9Y1,aY1,1eY,3bY4,3Y2,1Y2,aY,28Y4,39Y6,1Y2,1Y2,8Y1,5Y,5Y1,1dY2,3aY6,1Y"
    "2,1Y2,8Y1,5Y,5Y1,fY,cY3,3aY6,1Y2,1Y2,aY,aY1,1dY2,4bY5,1Y,1Y7,12Y1,3dY,2Y6,12Y,63Y,2Y5,1Y1,10Y,a3Y12,9Ya,1Y23,6eYb,1Y,2Y3,17Y3,4Y2,1Y2,2Y6,3Y3,dYb,1Y,a"
    "Y3,650Y2,21Y1,1eY1,1eY1,1eY1,42Y12,bcY1,22Y,76Yb,4Y8,deY4,39Y9,2Y13,4aY1,bY2,31Y4,30Ye,3cY2,1eY8,2Y1,39Ya,32Y12,52Y1,148Y21,36bYf,10Y2,2Y3,32dY19,910Y"
    "1f,207Y,19Y8,eY2,7639Y7,22Y1,46Y9,dbY4,2Y,1Y,5Y2,14Y,10Y,8Y,17Y4,58Y1,32Yf,1Y,39Y,26Y4,1cYb,2dY3,30Yb,25Y,43Yd,cY,8Y1,2dY2,32Y,1Y2,2Y1,5Y,2cY4,5Y,edY7"
    ",4f33Y,621Y34,1ccY,8Y,2bY4,56Y4,1eaY33,34cY19,a7Y2,1Y1,5Y3,314Y3,22Y1b,3Y,5Y16,125Y1,15Y5,32Y2,103Y2,35Yd,2dY1,bY2,2dY8,9Y,3dY2,24Yb,12Y1,39Y2,30Yc,eY"
    "1,5cY8,2Y,6Y,2Y,9dY9,17Y3,3aY6,2Y1,2Y1,aY,aY1,1cY9,1Y,2Y,1Y25,1Y9,1Y,2Y,1Y3,1Y1,3Y,1Y,61Yc,1Y2,6aY11,edY6,2Y6,1dY1,52Ye,1Y,6aYa,67Yd,101Yc,f7Y5,1Y1,2Y"
    "1,3Y,1Y,8eY6,2Y5,4Y,1cY9,2aY4,1Y3,12Ya,2eYd,c8Y7,58Y20,4eY7,1Y6,53Y15,1Yd,7aY5,3Y,1Y1,1Y2,1Y,3Y,42Y4,1Y1,1Y3,19Y2b,117Y3,9Y1,1Y,30Y6,3Y2,4bfY6e,ff1Yf9"
    "a,1d05Y2e,c11Y2c,133Y18,2Y18,7bY,1Y36,7Y3,5dY6,1801Y7,4ffY,9Y15,61Y72,2eabY,2361Y6,1Y10,2Y6,1Y1,1Y4,64Y,540Y1d,2Y,cfY1e,1Y15,8Y1,247Y,7e8Y19,6Y19,6Y19"
    ",c5b0Y5,1762Yb,5502Y10c9"
)


def _ranges(table):
    at = 0
    starts, ends, kinds = [], [], []
    for x in table.split(","):
        i = next(i for i, c in enumerate(x) if c in "OZSKMNPRXILVTY")
        at += int(x[:i], 16)
        starts.append(at)
        at += 1 + (int(x[i + 1:], 16) if x[i + 1:] else 0)
        ends.append(at)
        kinds.append(x[i])
    return starts, ends, kinds


_of = {}


def _look(table, n):
    if table not in _of:
        _of[table] = _ranges(table)
    starts, ends, kinds = _of[table]
    i = bisect_right(starts, n) - 1
    return kinds[i] if i >= 0 and n < ends[i] else ""


def alphabetic(c):
    """Whether Unicode calls it alphabetic, though str.isalpha does not."""
    return _look(LETTERS, ord(c)) != ""


def _kind(c):
    n = ord(c)
    if 0xAC00 <= n <= 0xD7A3:
        return "v" if (n - 0xAC00) % 28 == 0 else "t"
    return _look(TABLE, n)


def graphemes(s):
    """The list of the graphemes of s."""
    if s.isascii() and "\r\n" not in s:
        return list(s)
    out, start, before = [], 0, None
    flags = 0               # regional indicators right before
    emoji = 0               # 1: a pictograph and what extends it, 2: and then a joiner
    indic = 0               # 1: a consonant and what extends it, 2: and among that a linker
    for i, c in enumerate(s):
        k = _kind(c)
        if before is not None:
            if before == "O" or k == "O":
                together = c == "\n" and s[i - 1] == "\r"
            else:
                together = (k in ("M", "N", "K", "Z", "S") or before == "P"
                            or before == "L" and k in ("L", "V", "v", "t") or before in ("V", "v") and k in ("V", "T") or before in ("T", "t") and k == "T"
                            or k == "X" and emoji == 2 or k == "I" and indic == 2 or k == "R" and flags % 2 == 1)
            if not together:
                out.append(s[start:i])
                start = i
        flags = flags + 1 if k == "R" else 0
        emoji = 1 if k == "X" or emoji == 1 and k in ("M", "N", "K") else 2 if emoji == 1 and k == "Z" else 0
        indic = 1 if k == "I" else 2 if indic and k == "K" else indic if k in ("M", "Z") else 0
        before = k
    if s:
        out.append(s[start:])
    return out
