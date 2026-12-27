"""BaseExceptionGroup and ExceptionGroup; the compiler loads this module when a program names them."""


class BaseExceptionGroup(BaseException):
    def __new__(cls, message, exceptions, /):
        if not isinstance(message, str):
            raise TypeError(f"argument 1 must be str, not {type(message).__name__}")
        exceptions = tuple(exceptions)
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
        self = BaseException.__new__(cls, message, exceptions)
        self.message, self.exceptions = message, exceptions
        return self

    def __init__(self, message, exceptions, /):
        BaseException.__init__(self, message, exceptions)

    def __str__(self):
        n = len(self.exceptions)
        return f"{self.message} ({n} sub-exception{'s' if n != 1 else ''})"

    def __repr__(self):
        return f"{type(self).__name__}({self.message!r}, {list(self.exceptions)!r})"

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
        return self.derive(yes) if yes else None, self.derive(no) if no else None

    def subgroup(self, condition):
        return self.split(condition)[0]


class ExceptionGroup(BaseExceptionGroup, Exception):
    pass
