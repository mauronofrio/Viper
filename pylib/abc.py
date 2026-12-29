import _viper


def abstractmethod(f):
    f.__isabstractmethod__ = True
    return f


class abstractproperty(property):
    __isabstractmethod__ = True


class abstractclassmethod(classmethod):
    __isabstractmethod__ = True

    def __init__(self, callable):
        callable.__isabstractmethod__ = True
        super().__init__(callable)


class abstractstaticmethod(staticmethod):
    __isabstractmethod__ = True

    def __init__(self, callable):
        callable.__isabstractmethod__ = True
        super().__init__(callable)


class ABCMeta(type):
    __abstract__ = True

    def register(cls, sub):
        _viper.register(cls, sub)
        return sub

    def __instancecheck__(cls, o): return _viper.abc_check(cls, type(o))
    def __subclasscheck__(cls, c): return _viper.abc_check(cls, c)


class ABC(metaclass=ABCMeta):
    __abstract__ = True


def get_cache_token():
    return 0


def update_abstractmethods(cls):
    return cls
