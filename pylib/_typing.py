"""Type variables and Generic, which CPython implements in C. The rest of typing is the standard module."""


import sys
import _viper


def _idfunc(x): return x


_viper.nobind(_idfunc)


class NoDefaultType:
    __slots__ = ()
    __module__ = "typing"

    def __new__(cls, *args, **kwargs):
        if args or kwargs:
            raise TypeError("NoDefaultType takes no arguments")
        return NoDefault

    def __init_subclass__(cls): raise TypeError("type 'typing.NoDefaultType' is not an acceptable base type")
    def __repr__(self): return "typing.NoDefault"
    def __reduce__(self): return "NoDefault"


NoDefault = object.__new__(NoDefaultType)


def _typing():
    import typing
    return typing


class _Param:
    __module__ = "typing"

    def __or__(self, other): return _typing().Union[self, other]
    def __ror__(self, other): return _typing().Union[other, self]
    def __mro_entries__(self, bases): raise TypeError(f"Cannot subclass an instance of {type(self).__name__}")
    def __reduce__(self): return self.__name__

    def has_default(self): return self.__default__ is not NoDefault

    def _variance(self, covariant, contravariant, infer_variance):
        if covariant and contravariant:
            raise ValueError("Bivariant types are not supported.")
        if infer_variance and (covariant or contravariant):
            raise ValueError("Variance cannot be specified with infer_variance.")
        self.__covariant__, self.__contravariant__, self.__infer_variance__ = bool(covariant), bool(contravariant), bool(infer_variance)

    def __repr__(self):
        if self.__infer_variance__:
            return self.__name__
        return ("+" if self.__covariant__ else "-" if self.__contravariant__ else "~") + self.__name__


def _made_by(p):
    m = sys._getframemodulename(0)          # this module, written in C in CPython, has no frames
    if m is not None:
        p.__module__ = m


def _checked(value, message):
    return None if value is None else _typing()._type_check(value, message)


class TypeVar(_Param):
    __module__ = "typing"

    def __init_subclass__(cls): raise TypeError("type 'typing.TypeVar' is not an acceptable base type")

    def __init__(self, name, *constraints, bound=None, default=NoDefault, covariant=False, contravariant=False, infer_variance=False):
        _made_by(self)
        self._variance(covariant, contravariant, infer_variance)
        if len(constraints) == 1:
            raise TypeError("A single constraint is not allowed")
        if constraints and bound is not None:
            raise TypeError("Constraints cannot be combined with bound=...")
        self.__name__, self.__bound__, self.__default__ = name, _checked(bound, "Bound must be a type."), default
        self.__constraints__ = tuple(_checked(c, "TypeVar(name, constraint, ...): constraints must be types.") for c in constraints)

    def __typing_subst__(self, arg): return _typing()._typevar_subst(self, arg)

    def __typing_prepare_subst__(self, alias, args):
        params = alias.__parameters__
        i = params.index(self)
        if i < len(args):
            return args
        if i == len(args) and self.has_default():
            return (*args, self.__default__)
        raise TypeError(f"Too few arguments for {alias}; actual {len(args)}, expected at least {i + 1}")


class ParamSpecArgs:
    __module__ = "typing"

    def __init__(self, origin): self.__origin__ = origin
    def __repr__(self): return f"{self.__origin__.__name__}.args"
    def __eq__(self, o): return self.__origin__ is o.__origin__ if isinstance(o, ParamSpecArgs) else NotImplemented
    def __mro_entries__(self, bases): raise TypeError("Cannot subclass an instance of ParamSpecArgs")
    def __init_subclass__(cls): raise TypeError("type 'typing.ParamSpecArgs' is not an acceptable base type")


class ParamSpecKwargs:
    __module__ = "typing"

    def __init__(self, origin): self.__origin__ = origin
    def __repr__(self): return f"{self.__origin__.__name__}.kwargs"
    def __eq__(self, o): return self.__origin__ is o.__origin__ if isinstance(o, ParamSpecKwargs) else NotImplemented
    def __mro_entries__(self, bases): raise TypeError("Cannot subclass an instance of ParamSpecKwargs")
    def __init_subclass__(cls): raise TypeError("type 'typing.ParamSpecKwargs' is not an acceptable base type")


class ParamSpec(_Param):
    __module__ = "typing"

    def __init_subclass__(cls): raise TypeError("type 'typing.ParamSpec' is not an acceptable base type")

    def __init__(self, name, *, bound=None, default=NoDefault, covariant=False, contravariant=False, infer_variance=False):
        _made_by(self)
        self._variance(covariant, contravariant, infer_variance)
        self.__name__, self.__bound__, self.__default__ = name, _checked(bound, "Bound must be a type."), default

    @property
    def args(self): return ParamSpecArgs(self)

    @property
    def kwargs(self): return ParamSpecKwargs(self)

    def __typing_subst__(self, arg): return _typing()._paramspec_subst(self, arg)
    def __typing_prepare_subst__(self, alias, args): return _typing()._paramspec_prepare_subst(self, alias, args)


class TypeVarTuple(_Param):
    __module__ = "typing"

    def __init_subclass__(cls): raise TypeError("type 'typing.TypeVarTuple' is not an acceptable base type")

    def __init__(self, name, *, default=NoDefault):
        _made_by(self)
        self.__name__, self.__default__ = name, default

    def __repr__(self): return self.__name__
    def __iter__(self): return iter((_typing().Unpack[self],))
    def __typing_subst__(self, arg): raise TypeError("Substitution of bare TypeVarTuple is not supported")
    def __typing_prepare_subst__(self, alias, args): return _typing()._typevartuple_prepare_subst(self, alias, args)


class TypeAliasType:
    __module__ = "typing"

    def __init__(self, name, value, *, type_params=()):
        if not isinstance(type_params, tuple):
            raise TypeError("type_params must be a tuple")
        self.__name__, self._value, self.__type_params__ = name, value, type_params

    @property
    def __value__(self):
        if type(self._value) is _Lazy:
            self._value = self._value.get()
        return self._value

    @property
    def __parameters__(self): return tuple(_typing().Unpack[p] if isinstance(p, TypeVarTuple) else p for p in self.__type_params__)

    def __getitem__(self, args):
        if not self.__type_params__:
            raise TypeError("Only generic type aliases are subscriptable")
        import types
        return types.GenericAlias(self, args)

    def __or__(self, other): return _typing().Union[self, other]
    def __ror__(self, other): return _typing().Union[other, self]
    def __repr__(self): return self.__name__
    def __mro_entries__(self, bases): raise TypeError("type 'typing.TypeAliasType' is not an acceptable base type")
    def __init_subclass__(cls): raise TypeError("type 'typing.TypeAliasType' is not an acceptable base type")


class _Lazy:
    """The value of a `type X = ...` statement, computed when first asked for."""

    def __init__(self, get): self.get = get


def _param(kind, name, bound, constrained, default):
    """A type parameter in the syntax of PEP 695; `bound` and `default` are functions."""
    p = {"TypeVar": TypeVar, "ParamSpec": ParamSpec, "TypeVarTuple": TypeVarTuple}[kind](name)
    p.__infer_variance__ = True
    p.__dict__.pop("__module__", None)
    if bound is not None:
        p._constraints, p._bound = (_Lazy(bound), None) if constrained else ((), _Lazy(bound))
    if default is not None:
        p._default = _Lazy(default)
    return p


def _lazy(name):
    def get(self):
        v = getattr(self, name)
        if type(v) is _Lazy:
            v = v.get()
            setattr(self, name, v)
        return v
    return property(get, lambda self, v: setattr(self, name, v))


for _c in (TypeVar, ParamSpec, TypeVarTuple):
    _c.__default__ = _lazy("_default")
for _c in (TypeVar, ParamSpec):
    _c.__bound__ = _lazy("_bound")
TypeVar.__constraints__ = _lazy("_constraints")


class Generic:
    __module__ = "typing"
    __slots__ = ()
    _is_protocol = False

    def __class_getitem__(cls, args): return _typing()._generic_class_getitem(cls, args)
    def __init_subclass__(cls, *args, **kwargs): return _typing()._generic_init_subclass(cls, *args, **kwargs)
