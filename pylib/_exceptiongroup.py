"""BaseExceptionGroup and ExceptionGroup; the compiler loads this module when a program names them."""
import builtins


class BaseExceptionGroup(BaseException):
    def __new__(cls, message, exceptions, /):
        if not isinstance(message, str):
            raise TypeError(f"argument 1 must be str, not {type(message).__name__}")
        given, exceptions = exceptions, tuple(exceptions)
        if not exceptions:
            raise ValueError("second argument (exceptions) must be a non-empty sequence")
        for i, e in enumerate(exceptions):
            if not isinstance(e, BaseException):
                raise ValueError(f"Item {i} of second argument (exceptions) is not an exception")
        plain = all(isinstance(e, Exception) for e in exceptions)
        if cls is BaseExceptionGroup and plain:
            cls = ExceptionGroup
        if issubclass(cls, Exception) and not plain:
            raise TypeError("Cannot nest BaseExceptions in an ExceptionGroup" if cls is ExceptionGroup
                            else f"Cannot nest BaseExceptions in {cls.__name__!r}")
        self = BaseException.__new__(cls, message, given)
        self.message, self.exceptions = message, exceptions
        return self

    def __init__(self, message, exceptions, /):
        BaseException.__init__(self, message, exceptions)

    def __str__(self):
        n = len(self.exceptions)
        return f"{self.message} ({n} sub-exception{'s' if n != 1 else ''})"

    def __repr__(self):
        return f"{type(self).__name__}({self.message!r}, {self.args[1]!r})"

    def derive(self, excs):
        return BaseExceptionGroup(self.message, excs)

    def split(self, condition):
        test = condition if callable(condition) and not isinstance(condition, type) else lambda e: isinstance(e, condition)
        if test(self):
            return self, None
        yes, no = [], []
        for e in self.exceptions:
            if isinstance(e, BaseExceptionGroup):
                a, b = e.split(condition)
                if a is not None:
                    yes.append(a)
                if b is not None:
                    no.append(b)
            else:
                (yes if test(e) else no).append(e)
        return self._part(yes), self._part(no)

    def _part(self, excs):
        if not excs:
            return None
        g = self.derive(excs)
        g.__cause__, g.__context__, g.__suppress_context__ = self.__cause__, self.__context__, self.__suppress_context__
        if hasattr(self, "__notes__"):
            g.__notes__ = list(self.__notes__)
        return g

    def subgroup(self, condition):
        return self.split(condition)[0]


class ExceptionGroup(BaseExceptionGroup, Exception):
    pass


class _Star:
    """The bookkeeping of one `except*` statement."""

    def __init__(self, exc):
        self.orig = self.rest = exc
        self.group, self.new, self.same = isinstance(exc, BaseExceptionGroup), [], []

    def _match_(self, typ):
        for t in typ if isinstance(typ, tuple) else (typ,):
            if not (isinstance(t, type) and issubclass(t, BaseException)):
                raise TypeError("catching classes that do not inherit from BaseException is not allowed")
            if issubclass(t, BaseExceptionGroup):
                raise TypeError("catching ExceptionGroup with except* is not allowed. Use except instead.")
        if self.rest is None:
            return None
        if self.group:
            found, self.rest = self.rest.split(typ)
            return found
        if isinstance(self.rest, typ):
            self.rest = None
            return BaseExceptionGroup("", (self.orig,))
        return None

    def _raised_(self, exc, bare): (self.same if bare else self.new).append(exc)

    def _finish_(self):
        kept = self.same + ([] if self.rest is None else [self.rest])
        if not self.group:
            return (self.new + kept + [None])[0]
        if kept:
            leaves = set()
            for e in kept:
                _leaves(e, leaves)
            if self.rest is not self.orig:
                kept = [self.orig.split(lambda e: id(e) in leaves)[0]]
        out = self.new + kept
        return None if not out else out[0] if len(out) == 1 else BaseExceptionGroup("", out)


def _leaves(e, ids):
    if isinstance(e, BaseExceptionGroup):
        for x in e.exceptions:
            _leaves(x, ids)
    else:
        ids.add(id(e))


builtins.BaseExceptionGroup, builtins.ExceptionGroup = BaseExceptionGroup, ExceptionGroup
