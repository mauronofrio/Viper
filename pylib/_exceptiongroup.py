"""BaseExceptionGroup and ExceptionGroup; the compiler loads this module when a program names them."""
import builtins
from types import GenericAlias
import _viper


def _is_sequence(x):
    return hasattr(type(x), "__getitem__") and not isinstance(x, (dict, set, frozenset))


class BaseExceptionGroup(BaseException):
    def __new__(cls, *args, **kwargs):
        if len(args) != 2:
            raise TypeError(f"BaseExceptionGroup.__new__() takes exactly 2 arguments ({len(args)} given)")
        message, given = args
        if not isinstance(message, str):
            raise TypeError(f"BaseExceptionGroup.__new__() argument 1 must be str, not {type(message).__name__}")
        if not _is_sequence(given):
            raise TypeError("second argument (exceptions) must be a sequence")
        exceptions = tuple(given)
        if not exceptions:
            raise ValueError("second argument (exceptions) must be a non-empty sequence")
        for i, e in enumerate(exceptions):
            if not isinstance(e, BaseException):
                raise ValueError(f"Item {i} of second argument (exceptions) is not an exception")
        plain = all(isinstance(e, Exception) for e in exceptions)
        if cls is BaseExceptionGroup and plain:
            cls = ExceptionGroup
        if not plain and issubclass(cls, Exception):
            raise TypeError("Cannot nest BaseExceptions in an ExceptionGroup" if cls is ExceptionGroup
                            else f"Cannot nest BaseExceptions in {cls.__name__!r}")
        self = BaseException.__new__(cls, *args)
        _viper.group_fields(self, message, exceptions)
        return self

    def __str__(self):
        n = len(self.exceptions)
        return f"{self.message} ({n} sub-exception{'s' if n != 1 else ''})"

    __class_getitem__ = classmethod(GenericAlias)

    def derive(self, excs, /):
        return BaseExceptionGroup(self.message, excs)

    def split(self, matcher_value, /):
        return _split(self, _matcher(matcher_value), True)

    def subgroup(self, matcher_value, /):
        return _split(self, _matcher(matcher_value), False)[0]


class ExceptionGroup(BaseExceptionGroup, Exception):
    pass


BaseExceptionGroup.__module__ = ExceptionGroup.__module__ = "builtins"
_viper.group_class(BaseExceptionGroup)


def _is_exc_class(t):
    return isinstance(t, type) and issubclass(t, BaseException)


def _matcher(value):
    if callable(value) and not isinstance(value, type):
        return value
    if _is_exc_class(value) or type(value) is tuple and all(_is_exc_class(t) for t in value):
        return lambda e: isinstance(e, value)
    raise TypeError("expected an exception type, a tuple of exception types, or a callable (other than a class)")


def _split(exc, test, want_rest):
    if test(exc):
        return exc, None
    if not isinstance(exc, BaseExceptionGroup):
        return None, exc if want_rest else None
    yes, no = [], []
    for e in exc.exceptions:
        a, b = _split(e, test, want_rest)
        if a is not None:
            yes.append(a)
        if b is not None:
            no.append(b)
    return _part(exc, yes), _part(exc, no)


def _part(orig, excs):
    if not excs:
        return None
    g = orig.derive(excs)
    if not isinstance(g, BaseExceptionGroup):
        raise TypeError("derive must return an instance of BaseExceptionGroup")
    if (tb := orig.__traceback__) is not None:
        g.__traceback__ = tb
    g.__context__ = orig.__context__
    g.__cause__ = orig.__cause__
    notes = getattr(orig, "__notes__", None)
    if notes is not None and _is_sequence(notes):
        g.__notes__ = list(notes)
    return g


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
            pair, name = self.rest.split(typ), type(self.rest).__name__
            if type(pair) is not tuple:
                raise TypeError(f"{name}.split must return a tuple, not {type(pair).__name__}")
            if len(pair) < 2:
                raise TypeError(f"{name}.split must return a 2-tuple, got tuple of size {len(pair)}")
            found, self.rest = pair[:2]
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
                kept = [_split(self.orig, lambda e: id(e) in leaves, False)[0]]
        out = self.new + kept
        return None if not out else out[0] if len(out) == 1 else BaseExceptionGroup("", out)


def _leaves(e, ids):
    if isinstance(e, BaseExceptionGroup):
        for x in e.exceptions:
            _leaves(x, ids)
    else:
        ids.add(id(e))


builtins.BaseExceptionGroup, builtins.ExceptionGroup = BaseExceptionGroup, ExceptionGroup
