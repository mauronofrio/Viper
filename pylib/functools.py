_missing = object()


def reduce(function, iterable, initial=_missing):
    it = iter(iterable)
    if initial is _missing:
        try:
            value = next(it)
        except StopIteration:
            raise TypeError("reduce() of empty iterable with no initial value") from None
    else:
        value = initial
    for x in it:
        value = function(value, x)
    return value


def update_wrapper(wrapper, wrapped, assigned=None, updated=None):
    for a in ("__module__", "__name__", "__qualname__", "__doc__"):
        try:
            setattr(wrapper, a, getattr(wrapped, a))
        except AttributeError:
            pass
    for k, v in wrapped.__dict__.items():
        if k not in ("__name__", "__module__", "__qualname__", "__doc__"):
            setattr(wrapper, k, v)
    wrapper.__wrapped__ = wrapped
    return wrapper


def wraps(wrapped, assigned=None, updated=None):
    def deco(wrapper):
        return update_wrapper(wrapper, wrapped)
    return deco


class partial:
    def __init__(self, func, *args, **keywords):
        self.func = func
        self.args = args
        self.keywords = keywords

    def __call__(self, *args, **keywords):
        return self.func(*self.args, *args, **{**self.keywords, **keywords})

    def __repr__(self):
        parts = [repr(self.func)] + [repr(a) for a in self.args] + [f"{k}={v!r}" for k, v in self.keywords.items()]
        return "functools.partial(" + ", ".join(parts) + ")"


class _CacheInfo:
    def __init__(self, hits, misses, maxsize, currsize):
        self.hits, self.misses, self.maxsize, self.currsize = hits, misses, maxsize, currsize

    def __repr__(self):
        return f"CacheInfo(hits={self.hits}, misses={self.misses}, maxsize={self.maxsize}, currsize={self.currsize})"


def lru_cache(maxsize=128, typed=False):
    if callable(maxsize):
        return lru_cache(128)(maxsize)

    def deco(func):
        cache = {}
        hits = misses = 0

        def wrapper(*args, **kwargs):
            nonlocal hits, misses
            key = (args, tuple(kwargs.items())) if kwargs else args
            if typed:
                key = (key, tuple(type(a) for a in args))
            r = cache.get(key, _missing)
            if r is not _missing:
                hits += 1
                if maxsize is not None:
                    del cache[key]
                    cache[key] = r
                return r
            misses += 1
            r = func(*args, **kwargs)
            if maxsize is not None and len(cache) >= maxsize:
                if maxsize <= 0:
                    return r
                del cache[next(iter(cache))]
            cache[key] = r
            return r

        def cache_clear():
            nonlocal hits, misses
            cache.clear()
            hits = misses = 0

        def cache_info():
            return _CacheInfo(hits, misses, maxsize, len(cache))
        wrapper.cache_clear = cache_clear
        wrapper.cache_info = cache_info
        return update_wrapper(wrapper, func)
    return deco


def cache(func):
    return lru_cache(None)(func)


class cached_property:
    def __init__(self, func):
        self.func = func
        self.name = None

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        v = self.func(obj)
        obj.__setattr__(self.name, v)
        return v


def cmp_to_key(mycmp):
    class K:
        def __init__(self, obj):
            self.obj = obj

        def __lt__(self, other):
            return mycmp(self.obj, other.obj) < 0

        def __gt__(self, other):
            return mycmp(self.obj, other.obj) > 0

        def __eq__(self, other):
            return mycmp(self.obj, other.obj) == 0

        def __le__(self, other):
            return mycmp(self.obj, other.obj) <= 0

        def __ge__(self, other):
            return mycmp(self.obj, other.obj) >= 0
    return K


def total_ordering(cls):
    d = cls.__dict__
    if "__lt__" in d:
        ops = {"__gt__": lambda a, b: not (a < b) and a != b, "__le__": lambda a, b: a < b or a == b,
               "__ge__": lambda a, b: not a < b}
    elif "__le__" in d:
        ops = {"__ge__": lambda a, b: not a <= b or a == b, "__lt__": lambda a, b: a <= b and a != b,
               "__gt__": lambda a, b: not a <= b}
    elif "__gt__" in d:
        ops = {"__lt__": lambda a, b: not (a > b or a == b), "__ge__": lambda a, b: a > b or a == b,
               "__le__": lambda a, b: not a > b}
    elif "__ge__" in d:
        ops = {"__le__": lambda a, b: not a >= b or a == b, "__gt__": lambda a, b: a >= b and a != b,
               "__lt__": lambda a, b: not a >= b}
    else:
        raise ValueError("must define at least one ordering operation: < > <= >=")
    for name, f in ops.items():
        if name not in d:
            setattr(cls, name, f)
    return cls


def singledispatch(func):
    registry = {object: func}

    def dispatch(cls):
        for c in cls.__mro__[:-1]:
            if c in registry:
                return registry[c]
        found = [t for t in registry if t is not object and issubclass(cls, t)]      # abstract classes
        best = [t for t in found if not any(u is not t and issubclass(u, t) for u in found)]
        if len(best) > 1:
            raise RuntimeError(f"Ambiguous dispatch: {best[0]} or {best[1]}")
        return registry[best[0]] if best else registry[object]

    def register(cls, f=None):
        if f is None and not isinstance(cls, type) and getattr(cls, "__annotations__", None):      # @f.register reads the first annotation
            from typing import get_type_hints
            f, name = cls, next(iter(cls.__annotations__))
            cls = get_type_hints(f)[name]
            if not isinstance(cls, type) and not hasattr(cls, "__args__"):
                raise TypeError(f"Invalid annotation for {name!r}. {cls!r} is not a class.")
        if not isinstance(cls, type) and hasattr(cls, "__args__"):
            if f is None:
                return lambda g: register(cls, g)
            for c in cls.__args__:
                registry[c] = f
            return f
        if f is None:
            def deco(g):
                registry[cls] = g
                return g
            return deco
        registry[cls] = f
        return f

    def wrapper(*args, **kw):
        return dispatch(type(args[0]))(*args, **kw)
    wrapper.register = register
    wrapper.registry = registry
    wrapper.dispatch = dispatch
    return update_wrapper(wrapper, func)


class partialmethod:
    def __init__(self, func, /, *args, **keywords):
        self.func, self.args, self.keywords = func, args, keywords

    def __get__(self, obj, cls=None):
        f = self.func.__get__(obj, cls) if not hasattr(self.func, "__code__") and hasattr(type(self.func), "__get__") else None
        if f is not None:
            return partial(f, *self.args, **self.keywords)
        return partial(self.func, *(() if obj is None else (obj,)), *self.args, **self.keywords)


class singledispatchmethod:
    def __init__(self, func):
        self.dispatcher, self.func = singledispatch(func), func

    def register(self, cls, method=None):
        return self.dispatcher.register(cls, method)

    def __get__(self, obj, cls=None):
        def method(*args, **kwargs):
            f = self.dispatcher.dispatch(type(args[0]))
            return f(*args, **kwargs) if obj is None else f(obj, *args, **kwargs)
        method.register = self.register
        return method


WRAPPER_ASSIGNMENTS = ("__module__", "__name__", "__qualname__", "__doc__", "__annotations__")
WRAPPER_UPDATES = ("__dict__",)
