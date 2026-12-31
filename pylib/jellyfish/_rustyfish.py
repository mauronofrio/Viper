"""The compiled half of jellyfish 1 (Copyright (c) 2015 James Turk, MIT License: see LICENSE), made for Viper."""
from unicodedata import normalize as _normalize

from _graphemes import graphemes as _graphemes

__all__ = ["damerau_levenshtein_distance", "hamming_distance", "jaccard_similarity", "jaro_similarity", "jaro_winkler_similarity", "levenshtein_distance",
           "match_rating_codex", "match_rating_comparison", "nysiis", "soundex", "metaphone"]


def _text(*args):
    for x in args:
        if not isinstance(x, str):
            raise TypeError(f"'{type(x).__name__}' object is not an instance of 'str'")
        x.encode()              # an error for half of a surrogate pair


def levenshtein_distance(a, b):
    _text(a, b)
    if a == b:
        return 0
    a, b = _graphemes(a), _graphemes(b)
    if not a or not b:
        return len(a) + len(b)
    now = list(range(len(b) + 1))
    for r, x in enumerate(a, 1):
        before, now = now, [r]
        left = r
        for c, y in enumerate(b):
            left = min(before[c + 1] + 1, left + 1, before[c] + (x != y))
            now.append(left)
    return now[-1]


def damerau_levenshtein_distance(a, b):
    _text(a, b)
    if a == b:
        return 0
    a, b = _graphemes(a), _graphemes(b)
    infinite = len(a) + len(b)
    last = {}
    score = [[infinite] * (len(b) + 2), [infinite, *range(len(b) + 1)]]
    for i, x in enumerate(a, 1):
        row, before = [infinite, i], score[i]
        db = 0
        for j, y in enumerate(b, 1):
            i1, j1, cost = last.get(y, 0), db, 1
            if x == y:
                cost, db = 0, j
            row.append(min(before[j] + cost, row[j] + 1, before[j + 1] + 1, score[i1][j1] + (i - i1 - 1) + 1 + (j - j1 - 1)))
        score.append(row)
        last[x] = i
    return score[-1][-1]


def hamming_distance(a, b):
    _text(a, b)
    a, b = _graphemes(a), _graphemes(b)
    return abs(len(a) - len(b)) + sum(x != y for x, y in zip(a, b))


def jaccard_similarity(a, b, ngram_size=None):
    _text(a, b)
    if ngram_size is None:
        a, b = set(_words(a)), set(_words(b))
    else:
        if not hasattr(ngram_size, "__index__"):
            raise TypeError(f"'{type(ngram_size).__name__}' object cannot be interpreted as an integer")
        n = ngram_size.__index__()
        if n < 0:
            raise OverflowError("can't convert negative int to unsigned")
        if n >> 64:
            raise OverflowError("int too big to convert")
        if not n:
            raise ValueError("chunk size must be non-zero")
        a, b = ({x[i:i + n] for i in range(0, len(x), n)} for x in (a, b))
    both = len(a & b)
    union = len(a) + len(b) - both
    return both / union if union else 0.0


def _words(s):
    for c in "\x1c\x1d\x1e\x1f":        # blanks for str.split, not for Rust
        if c in s:
            import re
            return [x for x in re.split("[\t-\r \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+", s) if x]
    return s.split()


def _jaro(a, b, winkler, tolerant):
    a, b = _graphemes(a), _graphemes(b)
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    least = min(la, lb)
    reach = max(max(la, lb) // 2 - 1, 0)
    used, matched = [False] * lb, []
    for i, x in enumerate(a):
        for j in range(max(i - reach, 0), min(i + reach, lb - 1) + 1):
            if not used[j] and b[j] == x:
                used[j] = True
                matched.append(x)
                break
    common = len(matched)
    if not common:
        return 0.0
    swapped = sum(x != y for x, y in zip(matched, [y for y, u in zip(b, used) if u])) // 2
    weight = (common / la + common / lb + (common - swapped) / common) / 3.0
    if winkler and weight > 0.7:
        i = 0
        while i < min(least, 4) and a[i] == b[i]:
            i += 1
        if i:
            weight += i * 0.1 * (1.0 - weight)
        if tolerant and least > 4 and common > i + 1 and 2 * common >= least + i:
            weight += (1.0 - weight) * (common - i - 1.0) / (la + lb - i * 2.0 + 2.0)
    return weight


def jaro_similarity(a, b):
    _text(a, b)
    return _jaro(a, b, False, False)


def jaro_winkler_similarity(a, b, long_tolerance=None):
    _text(a, b)
    if long_tolerance is not None and not isinstance(long_tolerance, bool):
        raise TypeError(f"'{type(long_tolerance).__name__}' object is not an instance of 'bool'")
    return _jaro(a, b, True, long_tolerance)


def _codex(s):
    s = s.upper()
    if not all(c == " " or _alphabetic(c) for c in s):
        return None
    out, before = [], None
    for i, c in enumerate(_graphemes(s)):
        vowel = c in ("A", "E", "I", "O", "U")
        if i == 0 and vowel or not vowel and c != before:
            out.append(c)
        before = c
    s = "".join(out)
    return s[:3] + s[-3:] if len(s.encode()) > 6 else s


def _alphabetic(c):
    from _graphemes import alphabetic
    return c.isalpha() or not c.isascii() and alphabetic(c)


def match_rating_codex(a):
    _text(a)
    s = _codex(a)
    if s is None:
        raise ValueError("Strings must only contain alphabetical characters")
    return s


def match_rating_comparison(a, b):
    _text(a, b)
    a, b = _codex(a), _codex(b)
    if a is None or b is None:
        return None
    la, lb = len(a.encode()), len(b.encode())
    if la <= lb:
        a, b, la, lb = b, a, lb, la
    if la - lb >= 3:
        return None
    n = min(len(a), len(b))
    pairs = [(x, y) for x, y in zip(a, b) if x != y]
    ra = [x for x, _ in pairs] + list(a[n:])
    rb = [y for _, y in pairs] + list(b[n:])
    n = min(len(ra), len(rb))
    different = sum(x != y for x, y in zip(reversed(ra), reversed(rb)))
    score = 6 - (different + max(len(ra), len(rb)) - n)
    total = la + lb
    return score >= (5 if total <= 4 else 4 if total <= 7 else 3 if total <= 11 else 2)


def nysiis(a):
    _text(a)
    if not a:
        return ""
    s = a.upper()
    v = _graphemes(s)
    if s.startswith("MAC"):
        v[1] = "C"
    elif s.startswith("KN"):
        del v[0]
    elif s.startswith("K"):
        v[0] = "C"
    elif s.startswith(("PH", "PF")):
        v[0] = v[1] = "F"
    elif s.startswith("SCH"):
        v[1] = v[2] = "S"
    if s.endswith(("IE", "EE")):
        v[-2:] = ["Y"]
    elif s.endswith(("DT", "RT", "RD", "NT", "ND")):
        v[-2:] = ["D"]
    key, i, n = [v[0]], 1, len(v)
    while i < n:
        c, before = v[i], v[i - 1]
        after = v[i + 1] if i + 1 < n else None
        if c == "E" and after == "V":
            i += 1
            new = ("A", "F")
        elif c in ("A", "E", "I", "O", "U"):
            new = ("A",)
        elif c == "Q":
            new = ("G",)
        elif c == "Z":
            new = ("S",)
        elif c == "M":
            new = ("N",)
        elif c == "K":
            new = ("N",) if after == "N" else ("C",)
        elif c == "S" and after == "C" and i + 2 < n and v[i + 2] == "H":
            i += 2
            new = ("S", "S")
        elif c == "P" and after == "H":
            i += 1
            new = ("F",)
        elif c == "H" and (before not in ("A", "E", "I", "O", "U") or after not in ("A", "E", "I", "O", "U")):
            new = ("A",) if before in ("A", "E", "I", "O", "U") else (before,)
        elif c == "W" and before in ("A", "E", "I", "O", "U"):
            new = (before,)
        else:
            new = (c,)
        if new[-1] != key[-1]:
            key += new
        i += 1
    if key[-1] == "S" and len(key) > 1:
        key.pop()
    if key[-2:] == ["A", "Y"]:
        del key[-2]
    if key[-1] == "A" and len(key) > 1:
        key.pop()
    return "".join(key)


_SOUNDS = {c: n for n, x in (("1", "BFPV"), ("2", "CGJKQSXZ"), ("3", "DT"), ("4", "L"), ("5", "MN"), ("6", "R")) for c in x}


def soundex(a):
    _text(a)
    if not a:
        return ""
    v = _normalize("NFKD", a.upper())
    out = v[0]
    last = _SOUNDS.get(v[0])
    for c in v[1:]:
        n = _SOUNDS.get(c)
        if n:
            if n != last:
                out += n
                if len(out) == 4:
                    break
            last = n
        elif c != "H" and c != "W":
            last = None
    return out.ljust(4, "0")


def metaphone(a):
    _text(a)
    if not a:
        return ""
    s = a.upper()
    v = _normalize("NFKD", s)
    if s.startswith(("KN", "GN", "PN", "WR", "AE")):
        v = v[1:]
    out, i = [], 0
    while i < len(v):
        c = v[i]
        x = v[i + 1] if i + 1 < len(v) else "*"
        y = v[i + 2] if i + 2 < len(v) else "*"
        before = v[i - 1] if i else ""
        if c == x and c != "C":
            i += 1
            continue
        if c in "AEIOU":
            if not i or before == " ":
                out.append(c)
        elif c == "B":
            if before != "M" or x != "*":
                out.append("B")
        elif c == "C":
            if x == "I" and y == "A" or x == "H":
                i += 1
                out.append("X")
            elif x in "IEY":
                i += 1
                out.append("S")
            else:
                out.append("K")
        elif c == "D":
            if x == "G" and y in "IEY":
                i += 2
                out.append("J")
            else:
                out.append("T")
        elif c in "FJLMNR":
            out.append(c)
        elif c == "G":
            if x in "IEY":
                out.append("J")
            elif x == "H" and y not in "AEIOU" or x == "N" and y == "*":
                i += 1
            else:
                out.append("K")
        elif c == "H":
            if not i or x in "AEIOU" or before not in "AEIOU":
                out.append("H")
        elif c == "K":
            if before != "C":
                out.append("K")
        elif c == "P":
            if x == "H":
                i += 1
                out.append("F")
            else:
                out.append("P")
        elif c == "Q":
            out.append("K")
        elif c == "S":
            if x == "H":
                i += 1
                out.append("X")
            elif x == "I" and y in "OA":
                i += 2
                out.append("X")
            else:
                out.append("S")
        elif c == "T":
            if x == "I" and y in "OA":
                out.append("X")
            elif x == "H":
                i += 1
                out.append("0")
            elif x != "C" or y != "H":
                out.append("T")
        elif c == "V":
            out.append("F")
        elif c == "W":
            if not i and x == "H":
                i += 1
                out.append("W")
            elif x in "AEIOU":
                out.append("W")
        elif c == "X":
            if i:
                out += "K", "S"
            else:
                out.append("X" if x == "H" or x == "I" and y in "OA" else "S")
        elif c == "Y":
            if x in "AEIOU":
                out.append("Y")
        elif c == "Z":
            out.append("S")
        elif c == " ":
            if out and out[-1] != " ":
                out.append(" ")
        i += 1
    return "".join(out)
