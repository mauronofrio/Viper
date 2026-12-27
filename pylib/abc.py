import _viper


def abstractmethod(f):
    f.__isabstractmethod__ = True
    return f


class abstractproperty(property):
    __isabstractmethod__ = True


class ABCMeta(type):
    __abstract__ = True

    def register(cls, sub):
        _viper.register(cls, sub)
        return sub


class ABC:
    __abstract__ = True

    @classmethod
    def register(cls, sub):
        _viper.register(cls, sub)
        return sub


def get_cache_token():
    return 0


def update_abstractmethods(cls):
    return cls
