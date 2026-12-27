import _viper


def register(f, *a, **k):
    _viper.atexit(lambda: f(*a, **k))
    return f


def unregister(f):
    pass
