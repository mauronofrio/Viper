"""Writes pylib/_graphemes.py: what each code point is for the rules that divide a text into graphemes (UAX #29), found by asking the
jellyfish package, whose unicode-segmentation is the one to agree with (needs jellyfish 1.3). python tools/grapheme_tables.py"""
import itertools
from pathlib import Path

import jellyfish


def one(*parts): return jellyfish.levenshtein_distance("".join(parts), "") == 1


ACCENT, ZWJ, VIRAMA, KA, MAN, FLAG = "\u0301", "\u200d", "\u094d", "\u0915", "\U0001f468", "\U0001f1ee"


def kind(c):
    if not one(c, ACCENT): return "O"                                   # control characters, CR and LF
    if one("a", c):
        if c == ZWJ: return "Z"
        if not one(MAN, c, ZWJ, MAN): return "S"                        # a spacing mark
        if one(KA, c, KA): return "K"                                   # an Indic linker
        return "M" if one(KA, c, VIRAMA, KA) else "N"                   # N: ends an Indic conjunct
    if one(c, "a"): return "P"
    if one(c, FLAG): return "R"
    if one(c, ZWJ, MAN): return "X"                                     # pictographs
    if one(c, VIRAMA, KA): return "I"                                   # Indic consonants
    if "\uac00" <= c <= "\ud7a3": return ""                             # Hangul syllables: computed
    if one(c, "\uac00"): return "L"
    if one("\u1100", c): return "V"
    if one("\uac01", c): return "T"
    return ""


def letter(c):
    """Alphabetic for Rust, but not for str.isalpha."""
    if c.isalpha() or c.upper() != c: return ""
    try: jellyfish.match_rating_codex(c)
    except ValueError: return ""
    return "" if c == " " else "Y"


def write(name, of):
    found, start = [], 0
    for k, g in itertools.groupby(range(0x110000), lambda n: "" if 0xD800 <= n < 0xE000 else of(chr(n))):
        end = start + len(list(g))
        if k: found.append((start, end, k))
        start = end
    packed, at = [], 0
    for a, b, k in found:
        packed.append(f"{a - at:x}{k}" + (f"{b - a - 1:x}" if b - a > 1 else ""))
        at = b
    text = ",".join(packed)
    out = Path(__file__).parents[1] / "pylib" / "_graphemes.py"
    head, rest = out.read_text(encoding="utf-8").split(f"{name} = (", 1)
    lines = "\n".join(f'    "{text[i:i + 150]}"' for i in range(0, len(text), 150))
    out.write_text(head + f"{name} = (\n" + lines + "\n)\n" + rest.split("\n)\n", 1)[1], encoding="utf-8", newline="\n")
    print(name, len(found), "ranges", len(text), "characters")


write("TABLE", kind)
write("LETTERS", letter)
