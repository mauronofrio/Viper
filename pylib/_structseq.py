"""Named tuples written in C in CPython (os.stat_result, time.struct_time): some fields are attributes only."""


class structseq(tuple):
    _names = _more = ()

    def __new__(cls, sequence, dict=None):
        if not hasattr(sequence, "__iter__"):
            raise TypeError("constructor requires a sequence")
        v = tuple(sequence)
        n, k, most = len(v), len(cls._names), len(cls._names) + len(cls._more)
        if n < k or n > most:
            least = "" if not cls._more else "at least " if n < k else "at most "
            raise TypeError(f"{cls.__module__}.{cls.__name__}() takes a{'n ' + least if least else ' '}{k if n < k or not cls._more else most}-sequence ({n}-sequence given)")
        self = super().__new__(cls, v[:k])
        self._extra = v[k:]
        if dict:
            for f in dict:
                if f not in cls._more:
                    raise TypeError(f"{cls.__module__}.{cls.__name__}() got unexpected field name(s): {[f]!r}")
            self._extra += tuple([dict.get(f) for f in cls._more[n - k:]])
        return self

    def __repr__(self):
        return f"{type(self).__module__}.{type(self).__name__}({', '.join([f'{a}={b!r}' for a, b in zip(self._names, self)])})"

    def __reduce__(self): return type(self), (tuple(self), {f: getattr(self, f) for f in self._more})

    def __replace__(self, **changes):
        d = {f: getattr(self, f) for f in self._names + self._more}
        for f in changes:
            if f not in d:
                raise TypeError(f"Got unexpected field name(s): {[f]!r}")
        d.update(changes)
        return type(self)(tuple(d.values()))


def _item(i): return lambda self: self[i]
def _late(i): return lambda self: self._extra[i] if i < len(self._extra) else None


def fast(cls, v, k):
    """cls(v) for a tuple known to be right; k: how many fields are items."""
    self = tuple.__new__(cls, v[:k])
    self._extra = v[k:]
    return self


def make(name, module, fields, more="", unnamed=0):
    fields, more = tuple(fields.split()), tuple(more.split())
    d = {"_names": fields, "_more": more, "__module__": module, "__match_args__": fields[:len(fields) - unnamed], "n_fields": len(fields) + len(more),
         "n_sequence_fields": len(fields), "n_unnamed_fields": unnamed}
    for i, f in enumerate(more):
        d[f] = property(_late(i))
    for i, f in enumerate(fields):
        d.setdefault(f, property(_item(i)))
    return type(name, (structseq,), d)
