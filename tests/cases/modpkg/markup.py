class Markup(str):
    def __new__(cls, object="", encoding=None, errors="strict"):
        if hasattr(object, "__html__"):
            object = object.__html__()
        if encoding is None:
            return super().__new__(cls, object)
        return super().__new__(cls, object, encoding, errors)

    def __html__(self): return self
    def __add__(self, v): return self.__class__(super().__add__(self.escape(v)))
    def __radd__(self, v): return self.escape(v).__add__(self)
    def __mod__(self, v): return self.__class__(super().__mod__(escape(v)))
    def __repr__(self): return f"{self.__class__.__name__}({super().__repr__()})"
    def join(self, it): return self.__class__(super().join(map(self.escape, it)))
    @classmethod
    def escape(cls, s): return s if s.__class__ is cls else cls(escape(s))


def escape(s):
    if hasattr(s, "__html__"):
        return Markup(s.__html__())
    return Markup(str(s).replace("<", "&lt;").replace(">", "&gt;"))
