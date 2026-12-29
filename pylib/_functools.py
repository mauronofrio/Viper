"""What functools has in C: here in Python, compiled with the rest."""
import _viper
from _thread import RLock as _RLock
from reprlib import recursive_repr
from types import GenericAlias, MethodType

_missing = object()


def reduce(function, iterable, /, initial=_missing):
    try:
        it = iter(iterable)
    except TypeError:
        raise TypeError("reduce() arg 2 must support iteration") from None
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


def _extra(p): return {k: v for k, v in p.__dict__.items() if k not in ("func", "args", "keywords")} or None


class partial:
    def __new__(cls, func=_missing, /, *args, **keywords):
        if func is _missing:
            raise TypeError("type 'partial' takes at least one argument")
        if not callable(func):
            raise TypeError("the first argument must be callable")
        self = super().__new__(cls)
        if isinstance(func, partial) and not _extra(func):
            args = func.args + args
            keywords = {**func.keywords, **keywords}
            func = func.func
        self.func, self.args, self.keywords = func, args, keywords
        return self

    def __call__(self, /, *args, **keywords):
        return self.func(*self.args, *args, **({**self.keywords, **keywords} if self.keywords else keywords))

    @recursive_repr()
    def __repr__(self):
        cls = type(self)
        parts = [repr(self.func), *map(repr, self.args), *(f"{k}={v!r}" for k, v in self.keywords.items())]
        return f"{cls.__module__}.{cls.__qualname__}({', '.join(parts)})"

    def __reduce__(self):
        return type(self), (self.func,), (self.func, self.args, self.keywords or None, _extra(self))

    def __setstate__(self, state):
        if not isinstance(state, tuple) or len(state) != 4:
            raise TypeError("invalid partial state")
        func, args, kwds, namespace = state
        if not callable(func) or not isinstance(args, tuple) or (kwds is not None and not isinstance(kwds, dict)) or (namespace is not None and not isinstance(namespace, dict)):
            raise TypeError("invalid partial state")
        self.func, self.args, self.keywords = func, tuple(args), dict(kwds or {})
        self.__dict__.update(namespace or {})

    __class_getitem__ = classmethod(GenericAlias)


partial.__module__ = "functools"


class _Key:
    __slots__ = "obj", "_cmp"
    __hash__ = None

    def __init__(self, obj, cmp): self.obj, self._cmp = obj, cmp

    def __lt__(self, other): return self._cmp(self.obj, _obj(other)) < 0
    def __gt__(self, other): return self._cmp(self.obj, _obj(other)) > 0
    def __eq__(self, other): return self._cmp(self.obj, _obj(other)) == 0
    def __le__(self, other): return self._cmp(self.obj, _obj(other)) <= 0
    def __ge__(self, other): return self._cmp(self.obj, _obj(other)) >= 0


def _obj(k):
    if not isinstance(k, _Key):
        raise TypeError("other argument must be K instance")
    return k.obj


def cmp_to_key(mycmp): return lambda obj: _Key(obj, mycmp)


class _lru_cache_wrapper:
    def __init__(self, user_function, maxsize, typed, cache_info_type):
        if not callable(user_function):
            raise TypeError("the first argument must be callable")
        self._f, self._max, self._typed, self._info = user_function, maxsize, typed, cache_info_type
        self._cache, self._hits, self._misses = {}, 0, 0

    __call__ = _viper.lru_call                    # the calls without keywords and `typed`; the others come here

    def _call(self, /, *args, **kwargs):
        key = (args, _missing, *kwargs.items()) if kwargs else args
        if self._typed:
            key = (key, tuple([type(a) for a in args]), tuple([type(a) for a in kwargs.values()]))
        elif len(key) == 1 and (type(args[0]) is int or type(args[0]) is str):
            key = args[0]
        cache = self._cache
        r = cache.get(key, _missing)
        if r is not _missing:
            self._hits += 1
            if self._max is not None:
                try:
                    del cache[key]                # the most recent one goes last
                except KeyError:
                    pass
                cache[key] = r
            return r
        self._misses += 1
        r = self._f(*args, **kwargs)
        if self._max is not None:
            if self._max == 0:
                return r
            if len(cache) >= self._max and key not in cache:
                for old in cache:
                    break
                del cache[old]
        cache[key] = r
        return r

    def __get__(self, obj, cls=None): return self if obj is None else MethodType(self, obj)
    def cache_info(self): return self._info(self._hits, self._misses, self._max, len(self._cache))

    def cache_clear(self):
        self._cache.clear()
        self._hits = self._misses = 0

    def __repr__(self): return f"<functools._lru_cache_wrapper object at 0x{id(self):016X}>"
    def __copy__(self): return self
    def __deepcopy__(self, memo): return self
    def __reduce__(self): return self.__qualname__


_lru_cache_wrapper.__module__ = "functools"
for _f in (reduce, cmp_to_key):
    _viper.nobind(_f)

_lru_cache_wrapper._call                          # asked for by _viper.lru_call: named here, or it would be left out
