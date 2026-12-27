def abstractmethod(f):
    f.__isabstractmethod__ = True
    return f


class ABCMeta(type):
    __abstract__ = True


class ABC:
    __abstract__ = True
