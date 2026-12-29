import _ucd

unidata_version = _ucd.version
_missing = object()


def _texts(f, *a):
    for i, x in enumerate(a):
        if not isinstance(x, str):
            raise TypeError(f"{f}() argument {i + 1} must be str, not {'None' if x is None else type(x).__name__}")


class UCD:
    def __init__(self, version, old):
        self.unidata_version, self._old = version, old

    def _rec(self, c, f):
        return _ucd.rec(c, f, self._old)

    def category(self, c, /): return self._rec(c, "category")[0]
    def bidirectional(self, c, /): return self._rec(c, "bidirectional")[1]
    def combining(self, c, /): return self._rec(c, "combining")[2]
    def mirrored(self, c, /): return self._rec(c, "mirrored")[3]
    def east_asian_width(self, c, /): return self._rec(c, "east_asian_width")[4]

    def _number(self, c, default, i, what):
        v = self._rec(c, what)[i]
        if v != -1:
            return v
        if default is _missing:
            raise ValueError("not a decimal" if what == "decimal" else "not a digit" if what == "digit" else "not a numeric character")
        return default

    def decimal(self, c, default=_missing, /): return self._number(c, default, 5, "decimal")
    def digit(self, c, default=_missing, /): return self._number(c, default, 6, "digit")
    def numeric(self, c, default=_missing, /): return self._number(c, default, 7, "numeric")
    def decomposition(self, c, /): return _ucd.decomposition(c, self._old)
    def normalize(self, form, s, /): return _texts("normalize", form, s) or _ucd.normalize(form, s, self._old)
    def is_normalized(self, form, s, /): return _texts("is_normalized", form, s) or _ucd.normalize(form, s, self._old) == s

    def name(self, c, default=_missing, /):
        n = "" if self._old and self.category(c) == "Cn" else _ucd.name(c)
        if n:
            return n
        if default is _missing:
            raise ValueError("no such name")
        return default

    def lookup(self, name, /):
        c = _ucd.lookup(name)
        if c is None:
            raise KeyError(f"undefined character name '{name}'")
        return c


_now = UCD(unidata_version, False)
ucd_3_2_0 = UCD("3.2.0", True)
category, bidirectional, combining, mirrored = _now.category, _now.bidirectional, _now.combining, _now.mirrored
east_asian_width, decimal, digit, numeric = _now.east_asian_width, _now.decimal, _now.digit, _now.numeric
decomposition, normalize, is_normalized = _now.decomposition, _now.normalize, _now.is_normalized
name, lookup = _now.name, _now.lookup
