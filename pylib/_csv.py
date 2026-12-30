import _csvrt
__version__ = "1.0"
QUOTE_MINIMAL, QUOTE_ALL, QUOTE_NONNUMERIC, QUOTE_NONE, QUOTE_STRINGS, QUOTE_NOTNULL = 0, 1, 2, 3, 4, 5
_dialects = {}
_limit = 131072
_unset = object()


class Error(Exception):
    __module__ = "_csv"


def _char(name, c, none=True):
    if c is None and none:
        return c
    if not isinstance(c, str):
        raise TypeError(f'"{name}" must be string{" or None" if none else ""}, not {type(c).__name__}')
    if len(c) != 1:
        raise TypeError(f'"{name}" must be a 1-character string')
    return c


class Dialect:
    __module__ = "_csv"
    __slots__ = ("delimiter", "doublequote", "escapechar", "lineterminator", "quotechar", "quoting", "skipinitialspace", "strict", "_new")

    def __init__(self, dialect=None, delimiter=_unset, doublequote=_unset, escapechar=_unset, lineterminator=_unset,
                 quotechar=_unset, quoting=_unset, skipinitialspace=_unset, strict=_unset, **unknown):
        for name in unknown:
            raise TypeError(f"this function got an unexpected keyword argument '{name}'")
        if isinstance(dialect, str):
            dialect = get_dialect(dialect)

        def pick(v, name, default):
            return v if v is not _unset else getattr(dialect, name, default) if dialect is not None else default
        put = object.__setattr__
        delimiter, quotechar = _char("delimiter", pick(delimiter, "delimiter", ","), False), pick(quotechar, "quotechar", _unset)
        put(self, "delimiter", delimiter)
        put(self, "doublequote", bool(pick(doublequote, "doublequote", True)))
        escapechar = _char("escapechar", pick(escapechar, "escapechar", None))
        put(self, "escapechar", escapechar)
        end = pick(lineterminator, "lineterminator", "\r\n")
        if end is None:
            raise TypeError("lineterminator must be set")
        if not isinstance(end, str):
            raise TypeError('"lineterminator" must be a string')
        put(self, "lineterminator", end)
        given = pick(quoting, "quoting", _unset)
        quoting = (QUOTE_NONE if quotechar is None else QUOTE_MINIMAL) if given is _unset else given
        quotechar = _char("quotechar", '"' if quotechar is _unset else quotechar)
        put(self, "quotechar", quotechar)
        if type(quoting) is not int:
            raise TypeError('"quoting" must be an integer')
        put(self, "quoting", quoting)
        skip = bool(pick(skipinitialspace, "skipinitialspace", False))
        put(self, "skipinitialspace", skip)
        put(self, "strict", bool(pick(strict, "strict", False)))
        if not 0 <= quoting <= 5:
            raise TypeError('bad "quoting" value')
        if quoting != QUOTE_NONE and quotechar is None:
            raise TypeError("quotechar must be set if quoting enabled")
        for name, c, space in (("delimiter", delimiter, True), ("escapechar", escapechar, not skip), ("quotechar", quotechar, not skip)):
            if c is not None and (c in "\r\n" or c == " " and not space):
                raise ValueError(f"bad {name} value")
            if c is not None and c in end:
                raise ValueError(f"bad {name} or lineterminator value")
        for a, x, b, y in (("delimiter", delimiter, "escapechar", escapechar), ("delimiter", delimiter, "quotechar", quotechar), ("escapechar", escapechar, "quotechar", quotechar)):
            if x is not None and x == y:
                raise ValueError(f"bad {a} or {b} value")
        put(self, "_new", (delimiter, quotechar, escapechar, end, quoting, self.doublequote, skip, self.strict))

    def __setattr__(self, name, value):
        raise AttributeError(f"attribute '{name}' of '_csv.Dialect' objects is not writable" if name in Dialect.__slots__ else f"'_csv.Dialect' object has no attribute '{name}'")

    def __delattr__(self, name): self.__setattr__(name, None)

    def __reduce_ex__(self, protocol):
        raise TypeError("cannot pickle '_csv.Dialect' object")


def register_dialect(name, dialect=None, **kw):
    if not isinstance(name, str):
        raise TypeError("dialect name must be a string")
    _dialects[name] = Dialect(dialect, **kw)


def unregister_dialect(name):
    if name not in _dialects:
        raise Error("unknown dialect")
    del _dialects[name]


def get_dialect(name):
    if name not in _dialects:
        raise Error("unknown dialect")
    return _dialects[name]


def list_dialects():
    return list(_dialects)


def field_size_limit(*new):
    global _limit
    if len(new) > 1:
        raise TypeError(f"field_size_limit() takes at most 1 argument ({len(new)} given)")
    old = _limit
    if new:
        if type(new[0]) is not int:
            raise TypeError("limit must be an integer")
        _limit = new[0]
    return old


def _fixed(self, value=None): raise AttributeError("readonly attribute")


class Reader:
    __module__ = "_csv"

    def __init__(self, f, dialect=None, **kw):
        self._it = iter(f)
        self._d, self._n = Dialect(dialect, **kw), 0
        self._p = _csvrt.new(*self._d._new)

    dialect, line_num = property(lambda self: self._d, _fixed, _fixed), property(lambda self: self._n, _fixed, _fixed)

    def __iter__(self):
        return self

    def __next__(self):
        p = self._p
        _csvrt.reset(p)
        while True:
            try:
                line = next(self._it)
            except StopIteration:
                if not _csvrt.unfinished(p):
                    raise
                if self._d.strict:
                    raise Error("unexpected end of data") from None
                _csvrt.save(p)
                break
            if not isinstance(line, str):
                raise Error(f"iterator should return strings, not {type(line).__name__} (the file should be opened in text mode)")
            self._n += 1
            bad = _csvrt.line(p, line, _limit)
            if bad:
                raise Error(f"field larger than field limit ({_limit})" if bad == 1 else f"'{self._d.delimiter}' expected after '{self._d.quotechar}'" if bad == 2
                            else "new-line character seen in unquoted field - do you need to open the file with newline=''?")
            if _csvrt.complete(p):
                break
        return _csvrt.take(p)


def _is_number(x):
    t = type(x)
    return hasattr(t, "__index__") or hasattr(t, "__int__") or hasattr(t, "__float__") or isinstance(x, complex)


class Writer:
    __module__ = "_csv"

    def __init__(self, f, dialect=None, **kw):
        self._d = Dialect(dialect, **kw)
        self._write = getattr(f, "write", None)
        if not callable(self._write):
            raise TypeError('argument 1 must have a "write" method')
        self._p = _csvrt.new(*self._d._new)

    dialect = property(lambda self: self._d, _fixed, _fixed)

    def writerow(self, row, /):
        try:
            it = iter(row)
        except TypeError:
            raise Error(f"iterable expected, not {type(row).__name__}") from None
        r = _csvrt.join(self._p, it, _is_number)
        if type(r) is int:
            raise Error("need to escape, but no escapechar set" if r == 1 else "single empty field record must be quoted" if r == 3
                        else "empty field must be quoted if delimiter is a space and skipinitialspace is true")
        return self._write(r)

    def writerows(self, rows, /):
        for r in rows:
            self.writerow(r)


def reader(iterable, /, dialect=None, **kw): return Reader(iterable, dialect, **kw)
def writer(fileobj, /, dialect=None, **kw): return Writer(fileobj, dialect, **kw)
