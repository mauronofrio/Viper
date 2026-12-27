__version__ = "1.0"
QUOTE_MINIMAL, QUOTE_ALL, QUOTE_NONNUMERIC, QUOTE_NONE, QUOTE_STRINGS, QUOTE_NOTNULL = 0, 1, 2, 3, 4, 5
_dialects = {}
_limit = 131072


class Error(Exception):
    pass


class Dialect:
    def __init__(self, dialect=None, delimiter=None, doublequote=None, escapechar=None, lineterminator=None,
                 quotechar=None, quoting=None, skipinitialspace=None, strict=None):
        if isinstance(dialect, str):
            dialect = get_dialect(dialect)

        def pick(v, name, default):
            return v if v is not None else getattr(dialect, name, default) if dialect is not None else default
        self.delimiter = pick(delimiter, "delimiter", ",")
        self.doublequote = pick(doublequote, "doublequote", True)
        self.escapechar = pick(escapechar, "escapechar", None)
        self.lineterminator = pick(lineterminator, "lineterminator", "\r\n")
        self.quotechar = pick(quotechar, "quotechar", '"')
        self.quoting = pick(quoting, "quoting", QUOTE_MINIMAL)
        self.skipinitialspace = pick(skipinitialspace, "skipinitialspace", False)
        self.strict = pick(strict, "strict", False)
        if not isinstance(self.delimiter, str) or len(self.delimiter) != 1:
            raise TypeError('"delimiter" must be a 1-character string')


def register_dialect(name, dialect=None, **kw):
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


def field_size_limit(new=None):
    global _limit
    old = _limit
    if new is not None:
        _limit = new
    return old


class reader:
    def __init__(self, f, dialect="excel", **kw):
        self._it, self.dialect, self.line_num = iter(f), Dialect(dialect, **kw), 0

    def __iter__(self):
        return self

    def __next__(self):
        d = self.dialect
        row, cur, quoted, was_quoted, start = [], [], False, False, True
        q = d.quotechar if d.quoting != QUOTE_NONE else None
        while True:
            try:
                line = next(self._it)
            except StopIteration:
                if quoted:
                    if d.strict:
                        raise Error("unexpected end of data") from None
                    row.append("".join(cur))
                    return row
                raise
            self.line_num += 1
            i, n = 0, len(line)
            if not quoted and q is not None and q not in line and d.escapechar is None and not d.skipinitialspace \
                    and d.quoting == QUOTE_MINIMAL:
                line = line.rstrip("\r\n")
                return line.split(d.delimiter) if line else []
            while i < n:
                c = line[i]
                i += 1
                if quoted:
                    if c == d.escapechar and i < n:
                        cur.append(line[i])
                        i += 1
                    elif c == q:
                        if d.doublequote and i < n and line[i] == q:
                            cur.append(q)
                            i += 1
                        else:
                            quoted = False
                    else:
                        cur.append(c)
                elif c == d.delimiter:
                    row.append(self._field(cur, was_quoted))
                    cur, was_quoted, start = [], False, True
                elif c in "\r\n":
                    break
                elif c == d.escapechar and i < n:
                    cur.append(line[i])
                    i += 1
                    start = False
                elif c == q and start:
                    quoted = was_quoted = True
                    start = False
                elif c == " " and start and d.skipinitialspace:
                    pass
                else:
                    cur.append(c)
                    start = False
            if not quoted:
                if not row and not cur and not was_quoted:
                    return []
                row.append(self._field(cur, was_quoted))
                return row

    def _field(self, cur, was_quoted):
        s = "".join(cur)
        return float(s) if self.dialect.quoting == QUOTE_NONNUMERIC and not was_quoted and s else s


class writer:
    def __init__(self, f, dialect="excel", **kw):
        self._write, self.dialect = f.write, Dialect(dialect, **kw)

    def writerow(self, row):
        d, out = self.dialect, []
        q = d.quotechar
        special = d.delimiter + "\r\n" + (q or "") + (d.escapechar or "") + d.lineterminator
        row = list(row)
        for x in row:
            num = isinstance(x, (int, float))
            s = "" if x is None else x if isinstance(x, str) else str(x)
            need = False
            for c in special:
                if c in s:
                    need = True
                    break
            if d.quoting == QUOTE_NONE:
                if need:
                    if not d.escapechar:
                        raise Error("need to escape, but no escapechar set")
                    s = "".join([d.escapechar + c if c in special else c for c in s])
                out.append(s)
                continue
            quote = need or d.quoting == QUOTE_ALL or (d.quoting == QUOTE_NONNUMERIC and not num) \
                or (d.quoting == QUOTE_STRINGS and isinstance(x, str)) or (d.quoting == QUOTE_NOTNULL and x is not None) \
                or (not s and len(row) == 1)
            if quote:
                s = q + (s.replace(q, q + q) if d.doublequote else s.replace(q, (d.escapechar or "") + q)) + q
            out.append(s)
        return self._write(d.delimiter.join(out) + d.lineterminator)

    def writerows(self, rows):
        for r in rows:
            self.writerow(r)
