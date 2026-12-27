_none = object()


class Token:
    MISSING = _none

    def __init__(self, var, old):
        self.var, self.old_value = var, old


class ContextVar:
    def __init__(self, name, *, default=_none):
        self.name, self._default, self._v = name, default, _none

    def get(self, default=_none):
        if self._v is not _none:
            return self._v
        if default is not _none:
            return default
        if self._default is not _none:
            return self._default
        raise LookupError(self)

    def set(self, value):
        t = Token(self, self._v)
        self._v = value
        return t

    def reset(self, token):
        self._v = token.old_value


class Context:
    def run(self, f, *a, **k):
        return f(*a, **k)


def copy_context():
    return Context()
