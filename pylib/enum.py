class auto:
    """Its value is set once the class is complete; `A | B` in the class body is computed then too."""
    def __init__(self, op=None, a=None, b=None):
        self.value, self._op, self._a, self._b = None, op, a, b

    def _get(self):
        if self._op is None:
            return self.value
        a, b = [x._get() if isinstance(x, auto) else x for x in (self._a, self._b)]
        return a | b if self._op == "|" else a & b if self._op == "&" else a ^ b

    def __or__(self, o): return auto("|", self, o)
    def __ror__(self, o): return auto("|", o, self)
    def __and__(self, o): return auto("&", self, o)
    def __rand__(self, o): return auto("&", o, self)
    def __xor__(self, o): return auto("^", self, o)
    def __rxor__(self, o): return auto("^", o, self)


class EnumMeta(type):
    def __iter__(cls):
        return iter(list(cls._member_map_.values()))

    def __len__(cls):
        return len(cls._member_map_)

    def __reversed__(cls):
        return reversed(list(cls._member_map_.values()))

    def __getitem__(cls, name):
        return cls.__members__[name]

    def __contains__(cls, x):
        return isinstance(x, cls) or x in cls._value2member_

    def __call__(cls, value, names=None, *, module=None, qualname=None, type=None, start=1, boundary=None):
        if names is not None:
            if isinstance(names, str):
                names = names.replace(",", " ").split()
            if not isinstance(names, dict):
                names = list(names)
                if names and isinstance(names[0], str):
                    last, pairs = [], []
                    for n in names:
                        last.append(cls._generate_next_value_(n, start, len(last), last))
                        pairs.append((n, last[-1]))
                    names = pairs
            return cls.__class__(value, (cls,) if type is None else (type, cls), dict(names))
        if isinstance(value, cls):
            return value
        m = cls._value2member_.get(value)
        if m is None:
            m = cls._missing_(value)
        if m is None:
            raise ValueError(f"{value!r} is not a valid {cls.__name__}")
        return m

    def __repr__(cls):
        return f"<{'flag' if issubclass(cls, _flag[0]) else 'enum'} {cls.__name__!r}>"


EnumType = EnumMeta


_flag = [()]       # Flag, once it exists


class Enum(metaclass=EnumMeta):
    _member_map_ = {}
    __members__ = {}
    _value2member_ = {}
    _base_ = None

    def __init_subclass__(cls):
        own = cls.__dict__
        members, by_value, by_name = {}, {}, {}
        last = []
        ns = {}
        base = maker = None          # mixed-in data type, class providing __new__
        for c in cls.__mro__:
            if c is object:
                break
            if maker is None and "__new__" in c.__dict__ and not c.__module__ == "builtins":
                maker = c
            if not issubclass(c, Enum) and c is not Enum and (base is None or issubclass(base, c)) \
                    and (issubclass(c, (int, float, str, bytes, tuple, list, dict)) or "__new__" in c.__dict__):
                base = base or c
        cls._base_ = base
        for name, value in own.items():
            if name.startswith("_") or callable(value) or isinstance(value, (property, staticmethod, classmethod)) \
                    or hasattr(type(value), "__get__"):
                continue
            ns[name] = value
        for name, value in ns.items():
            if isinstance(value, auto):
                if value._op is None and value.value is None:
                    value.value = cls._generate_next_value_(name, 1, len(last), last)
                value = value._get()
            if isinstance(value, tuple) and any(isinstance(x, auto) for x in value):
                value = tuple(cls._generate_next_value_(name, 1, len(last), last) if isinstance(x, auto) else x for x in value)
            args = value if isinstance(value, tuple) and base is not tuple else (value,)
            if maker is not None:
                m = maker.__new__(cls, *args)
            else:
                m = object.__new__(cls) if base is None else object.__new__(cls, *args)
            object.__setattr__(m, "_name_", name)
            if "_value_" not in m.__dict__:
                object.__setattr__(m, "_value_", value if base is None or base in (int, str) and not isinstance(value, tuple) else base(*args))
            if hasattr(cls, "__init__") and cls._has_init_():
                m.__init__(*args)
            value = m._value_
            last.append(value)
            if value in by_value:
                m = by_value[value]
            else:
                by_value[value] = m
                if not issubclass(cls, _flag[0]) or value and value & (value - 1) == 0:
                    members[name] = m        # several bits or none: an alias, not listed
            by_name[name] = m
            setattr(cls, name, m)
        cls._member_map_ = members
        cls._value2member_ = by_value
        cls.__members__ = by_name

    @classmethod
    def _has_init_(cls):
        return any("__init__" in c.__dict__ for c in cls.__mro__ if c is not object)

    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return max(last_values) + 1 if last_values else start

    @classmethod
    def _missing_(cls, value):
        return None

    @property
    def name(self):
        return self._name_

    @property
    def value(self):
        return self._value_

    def __repr__(self):
        return f"<{type(self).__name__}.{self._name_}: {self._value_!r}>"

    def __str__(self):
        return f"{type(self).__name__}.{self._name_}"

    def __format__(self, spec):
        return format(str(self), spec)

    def __hash__(self):
        return hash(self._name_ if type(self)._base_ is None else self._value_)

    def __eq__(self, other):
        if type(self)._base_ is None:
            return self is other
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)

    def __copy__(self):
        return self

    def __reduce_ex__(self, proto):
        return self.__class__, (self._value_,)

    def __deepcopy__(self, memo):
        return self


class IntEnum(int, Enum):
    def __str__(self):
        return str(self._value_)

    def __format__(self, spec):
        return format(self._value_, spec)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


class StrEnum(str, Enum):
    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return name.lower()

    def __str__(self):
        return self._value_

    def __format__(self, spec):
        return format(self._value_, spec)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


class Flag(Enum):
    _keep_ = False

    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return 1 << max(v.bit_length() for v in last_values) if last_values else 1

    @classmethod
    def _missing_(cls, value):
        if not isinstance(value, int):
            return None
        mask = 0
        for m in cls._value2member_.values():
            if m._name_ in cls.__members__:
                mask |= m._value_
        if value < 0:
            value += max(1 << mask.bit_length(), 1 << value.bit_length())
            if value in cls._value2member_:
                return cls._value2member_[value]
        extra = value & ~mask
        if extra and not cls._keep_:
            n = max(mask.bit_length(), value.bit_length())
            raise ValueError(f"{cls!r} invalid value {value}\n    given 0b0 {value:0{n}b}\n  allowed 0b0 {mask:0{n}b}")
        parts = [n for n, m in cls._member_map_.items() if m._value_ & value]
        if extra and parts:
            parts.append(str(extra))
        m = object.__new__(cls, value) if issubclass(cls, int) else object.__new__(cls)
        object.__setattr__(m, "_name_", "|".join(parts) if parts else None)
        object.__setattr__(m, "_value_", value)
        cls._value2member_[value] = m
        return m

    def _val(self, o):
        return o._value_ if isinstance(o, Flag) else o

    def __or__(self, o):
        return type(self)(self._value_ | self._val(o))

    def __ror__(self, o): return type(self)(self._value_ | o)
    def __rand__(self, o): return type(self)(self._value_ & o)
    def __rxor__(self, o): return type(self)(self._value_ ^ o)

    def __and__(self, o):
        return type(self)(self._value_ & self._val(o))

    def __xor__(self, o):
        return type(self)(self._value_ ^ self._val(o))

    def __invert__(self):
        if self._keep_:
            return type(self)(~self._value_)
        mask = 0
        for m in type(self)._member_map_.values():
            mask |= m._value_
        return type(self)(mask & ~self._value_)

    def __bool__(self):
        return bool(self._value_)

    def __contains__(self, o):
        return o._value_ & self._value_ == o._value_

    def __iter__(self):
        return iter([m for m in type(self) if m._value_ & self._value_ and m._value_ & (m._value_ - 1) == 0])

    def __repr__(self):
        c = type(self).__name__
        return f"<{c}.{self._name_}: {self._value_!r}>" if self._name_ else f"<{c}: {self._value_!r}>"

    def __str__(self):
        c = type(self).__name__
        return f"{c}.{self._name_}" if self._name_ else f"{c}({self._value_!r})"


_flag[0] = Flag


class IntFlag(int, Flag):
    _keep_ = True
    __or__ = Flag.__or__
    __and__ = Flag.__and__
    __xor__ = Flag.__xor__
    __ror__ = Flag.__ror__
    __rand__ = Flag.__rand__
    __rxor__ = Flag.__rxor__
    __invert__ = Flag.__invert__
    __repr__ = Flag.__repr__
    __bool__ = Flag.__bool__

    def __str__(self):
        return str(self._value_)

    def __hash__(self):
        return hash(self._value_)

    def __eq__(self, other):
        return self._value_ == (other._value_ if isinstance(other, Enum) else other)


def unique(cls):
    dup = [(n, m._name_) for n, m in cls.__members__.items() if n != m._name_]
    if dup:
        raise ValueError(f"duplicate values found in {cls!r}: " + ", ".join(f"{a} -> {b}" for a, b in dup))
    return cls


def _global_repr(self):
    return f"{type(self).__module__}.{self.name}"


def global_enum(cls, update_str=False):
    """The compiler also copies the members into the module's namespace."""
    cls.__repr__ = _global_repr
    return cls


def _simple_enum(etype=Enum, *, boundary=None, use_args=None):
    def convert(cls):
        ns = {k: v for k, v in cls.__dict__.items() if k not in ("__dict__", "__weakref__")}
        return type(etype)(cls.__name__, (etype,), ns)
    return convert


def verify(*checks):
    return lambda cls: cls


def member(x): return x


ReprEnum = Enum
EnumType = EnumMeta
property = property
